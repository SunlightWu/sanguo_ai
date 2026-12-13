import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints
from sqlmodel import Session, col, select

from app.api.deps import CurrentUser, SessionDep
from app.ask.models import TERMINAL, AskEvent, AskRun, AskSession
from app.ask.submission import SubmissionConflict, queue_question
from app.core.config import settings
from app.core.db import engine
from app.corpus.search import SourcePassage, published_version_ids

router = APIRouter(prefix="/ask", tags=["ask"])
logger = logging.getLogger("uvicorn.error.ask.business")


class AskAvailability(BaseModel):
    published_volumes: int
    model_configured: bool


class SessionSummary(BaseModel):
    id: uuid.UUID
    title: str
    updated_at: datetime


class AskCitation(BaseModel):
    number: int
    source: SourcePassage


class RunPublic(BaseModel):
    id: uuid.UUID
    question: str
    status: Literal["queued", "retrieving", "answering", "completed", "failed"]
    answer: str | None
    error: str | None
    citations: list[AskCitation]
    created_at: datetime


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


def get_owned_session(
    session: SessionDep, user: CurrentUser, session_id: uuid.UUID, *, lock: bool = False
) -> AskSession:
    query = select(AskSession).where(
        AskSession.id == session_id, AskSession.user_id == user.id
    )
    result = session.exec(query.with_for_update() if lock else query).one_or_none()
    if result is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return result


def get_owned_run(session: SessionDep, user: CurrentUser, run_id: uuid.UUID) -> AskRun:
    result = session.exec(
        select(AskRun)
        .join(AskSession, col(AskSession.id) == col(AskRun.session_id))
        .where(AskRun.id == run_id, AskSession.user_id == user.id)
    ).one_or_none()
    if result is None:
        raise HTTPException(status_code=404, detail="问史任务不存在")
    return result


@router.get("/availability")
def read_availability(session: SessionDep, _user: CurrentUser) -> AskAvailability:
    try:
        response = httpx.get(f"{settings.AI_SERVICE_URL.rstrip('/')}/health", timeout=3)
        response.raise_for_status()
        configured = bool(response.json().get("model_configured"))
    except (httpx.HTTPError, ValueError):
        configured = False
    return AskAvailability(
        published_volumes=len(published_version_ids(session)),
        model_configured=configured,
    )


@router.get("/sessions")
def list_sessions(session: SessionDep, user: CurrentUser) -> list[SessionSummary]:
    rows = list(session.exec(
        select(AskSession)
        .where(AskSession.user_id == user.id)
        .order_by(col(AskSession.updated_at).desc(), col(AskSession.id))
        .limit(100)
    ))
    logger.info("[业务问史] 查询会话列表：用户=%s，数量=%d", user.id, len(rows))
    return [SessionSummary.model_validate(row, from_attributes=True) for row in rows]


@router.post("/sessions", status_code=201)
def create_session(session: SessionDep, user: CurrentUser) -> SessionSummary:
    row = AskSession(user_id=user.id)
    session.add(row)
    session.commit()
    logger.info("[业务问史] 创建会话：用户=%s，会话=%s", user.id, row.id)
    return SessionSummary.model_validate(row, from_attributes=True)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session: SessionDep, user: CurrentUser, session_id: uuid.UUID) -> None:
    conversation = get_owned_session(session, user, session_id)
    session.delete(conversation)
    session.commit()
    logger.info("[业务问史] 删除会话：用户=%s，会话=%s", user.id, session_id)


@router.get("/sessions/{session_id}/runs")
def list_runs(
    session: SessionDep, user: CurrentUser, session_id: uuid.UUID
) -> list[RunPublic]:
    get_owned_session(session, user, session_id)
    rows = list(session.exec(
        select(AskRun)
        .where(AskRun.session_id == session_id)
        .order_by(col(AskRun.created_at), col(AskRun.id))
    ))
    logger.info("[业务问史] 查询问答记录：用户=%s，会话=%s，数量=%d", user.id, session_id, len(rows))
    return [RunPublic.model_validate(row, from_attributes=True) for row in rows]


@router.post("/sessions/{session_id}/runs", status_code=202)
def submit_question(
    session: SessionDep, user: CurrentUser, session_id: uuid.UUID, body: Question
) -> RunPublic:
    logger.info("[业务问史] 收到问题：用户=%s，会话=%s，问题=%r", user.id, session_id, body.question)
    # 锁定会话行，使同一会话的并发提交依次检查是否已有进行中的任务。
    conversation = get_owned_session(session, user, session_id, lock=True)
    try:
        run = queue_question(session, conversation, body.question)
    except SubmissionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RunPublic.model_validate(run, from_attributes=True)


@router.get("/runs/{run_id}")
def read_run(session: SessionDep, user: CurrentUser, run_id: uuid.UUID) -> RunPublic:
    run = get_owned_run(session, user, run_id)
    logger.info("[业务问史] 查询任务：用户=%s，任务=%s，状态=%s，回答长度=%d，引用数=%d", user.id, run_id, run.status, len(run.answer or ""), len(run.citations))
    return RunPublic.model_validate(run, from_attributes=True)


def read_events(run_id: uuid.UUID, after: int) -> tuple[list[AskEvent], bool]:
    with Session(engine) as session:
        run = session.get(AskRun, run_id)
        events = list(
            session.exec(
                select(AskEvent)
                .where(AskEvent.run_id == run_id, col(AskEvent.id) > after)
                .order_by(col(AskEvent.id))
            )
        )
        return events, run is None or run.status in TERMINAL


@router.get("/runs/{run_id}/events", response_class=StreamingResponse)
def stream_events(
    session: SessionDep,
    user: CurrentUser,
    run_id: uuid.UUID,
    after: Annotated[int, Query(ge=0)] = 0,
) -> StreamingResponse:
    get_owned_run(session, user, run_id)
    # 鉴权后释放请求的数据库连接，后续每次事件轮询使用短会话。
    session.close()
    logger.info("[业务问史] 前端建立事件流：用户=%s，任务=%s，续接游标=%d", user.id, run_id, after)

    async def events() -> AsyncIterator[str]:
        cursor = after
        for tick in range(90):
            updates, terminal = await run_in_threadpool(read_events, run_id, cursor)
            for event in updates:
                assert event.id is not None
                cursor = event.id
                logger.info("[业务问史] 推送前端事件：任务=%s，事件=%d，状态=%s，增量=%r", run_id, cursor, event.status, event.delta)
                yield f"id: {cursor}\ndata: {json.dumps({'status': event.status, 'delta': event.delta}, ensure_ascii=False)}\n\n"
            if terminal:
                logger.info("[业务问史] 事件流结束：任务=%s，最后事件=%d", run_id, cursor)
                return
            if tick % 10 == 0:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
