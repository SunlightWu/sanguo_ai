"""Business-side task orchestration; model and vector inference run in ai-service."""
import json
import logging
import re
import threading
import time
import uuid
from datetime import timedelta

import httpx
from sqlalchemy import and_, or_
from sqlmodel import Session, col, select

from app.ask.models import TERMINAL, AskEvent, AskRun, now, record_status
from app.core.config import settings
from app.core.db import engine

logger = logging.getLogger("uvicorn.error.ask.dispatcher")
INSUFFICIENT = "已发布史料中没有找到足够的依据。可以换个问法，或补充人物、事件和年代。"
LEASE = timedelta(minutes=10)


def claim() -> tuple[uuid.UUID, int, str, list[uuid.UUID], list[dict]] | None:
    # 跳过其他执行者锁定的任务，并允许重新领取租约已过期的任务。
    with Session(engine) as db:
        run = db.exec(
            select(AskRun).where(or_(AskRun.status == "queued", and_(
                col(AskRun.status).in_(["retrieving", "answering"]),
                col(AskRun.lease_until) < now(),
            ))).order_by(col(AskRun.created_at)).limit(1).with_for_update(skip_locked=True)
        ).one_or_none()
        if not run:
            return None
        if run.attempt >= 3:
            run.error = "问史任务多次中断，请重新提问。"
            run.lease_until = None
            record_status(db, run, "failed")
            db.commit()
            logger.warning("[业务问史] 任务重试次数已用尽：任务=%s，尝试次数=%d", run.id, run.attempt)
            return None
        run.attempt += 1
        run.answer = ""
        run.lease_until = now() + LEASE
        record_status(db, run, "retrieving")
        previous = db.exec(select(AskRun.question, AskRun.answer).where(
            AskRun.session_id == run.session_id, AskRun.status == "completed",
            col(AskRun.created_at) < run.created_at,
        ).order_by(col(AskRun.created_at).desc()).limit(4)).all()
        result = (run.id, run.attempt, run.question,
                  [uuid.UUID(v) for v in run.version_ids],
                  [{"question": q, "answer": (a or "")[:1600]} for q, a in reversed(previous)])
        db.commit()
        logger.info(
            "[业务问史] 领取任务：任务=%s，会话=%s，第%d次尝试，问题=%r，版本数=%d，历史轮数=%d",
            run.id, run.session_id, run.attempt, run.question, len(run.version_ids), len(result[4]),
        )
        return result


def update(run_id: uuid.UUID, attempt: int, status: str, *, delta: str = "",
           answer: str | None = None, citations: list[dict] | None = None,
           error: str | None = None) -> bool:
    with Session(engine) as db:
        run = db.exec(select(AskRun).where(AskRun.id == run_id).with_for_update()).one_or_none()
        # 任务被重新领取后，旧执行者可能仍在返回结果。只接受当前尝试的写入。
        if not run or run.attempt != attempt or run.status in TERMINAL:
            logger.warning("[业务问史] 忽略过期更新：任务=%s，尝试=%d，目标状态=%s", run_id, attempt, status)
            return False
        if delta:
            run.answer = (run.answer or "") + delta
            db.add(AskEvent(run_id=run_id, status=run.status, delta=delta))
        elif status != run.status:
            record_status(db, run, status)
        if status in TERMINAL:
            run.answer = answer
            run.citations = citations or []
            run.error = error
            run.lease_until = None
        else:
            run.lease_until = now() + LEASE
        db.add(run)
        db.commit()
        if delta:
            logger.info("[业务问史] 保存回答增量：任务=%s，内容=%r，累计长度=%d", run_id, delta, len(run.answer or ""))
        else:
            logger.info("[业务问史] 更新任务状态：任务=%s，状态=%s，回答=%r，引用=%s，错误=%r", run_id, status, answer, citations, error)
        return True


def process(task: tuple[uuid.UUID, int, str, list[uuid.UUID], list[dict]]) -> None:
    run_id, attempt, question, version_ids, history = task
    try:
        logger.info("[业务问史] 请求 AI 服务：任务=%s，地址=%s，问题=%r，版本数=%d，历史=%s", run_id, settings.AI_SERVICE_URL, question, len(version_ids), history)
        with httpx.Client(base_url=settings.AI_SERVICE_URL, timeout=httpx.Timeout(180, connect=10)) as client:
            answer = ""
            evidence: list[dict] = []
            finished = False
            with client.stream("POST", "/generate", json={"run_id": str(run_id), "question": question, "history": history, "version_ids": [str(v) for v in version_ids]}) as response:
                logger.info("[业务问史] AI 服务已响应：任务=%s，HTTP状态=%d", run_id, response.status_code)
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    if event.get("error"):
                        logger.error("[业务问史] AI 服务返回错误：任务=%s，错误=%r", run_id, event["error"])
                        raise ValueError(event["error"])
                    if "sources" in event:
                        evidence = event["sources"]
                        logger.info("[业务问史] 收到检索结果：任务=%s，片段数=%d", run_id, len(evidence))
                        for number, source in enumerate(evidence, 1):
                            logger.info("[业务问史] 引用候选%d：卷=%s，篇=%s，类型=%s，段落ID=%s，正文预览=%r", number, source.get("volume"), source.get("chapter"), source.get("kind"), source.get("passage_id"), str(source.get("text", ""))[:200])
                        if not update(run_id, attempt, "answering"):
                            return
                        continue
                    if event.get("done"):
                        finished = True
                        logger.info("[业务问史] AI 流结束：任务=%s，已接收回答=%r", run_id, answer)
                        break
                    delta = event.get("delta", "")
                    if delta:
                        answer += delta
                        logger.info("[业务问史] 收到 AI 增量：任务=%s，内容=%r", run_id, delta)
                        if not update(run_id, attempt, "answering", delta=delta):
                            return
            if not finished:
                raise ValueError("AI stream ended before completion")
            numbers = list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d+)\]", answer)))
            logger.info("[业务问史] 校验引用编号：任务=%s，编号=%s，候选数=%d", run_id, numbers, len(evidence))
            valid_numbers = [n for n in numbers if 1 <= n <= len(evidence)]
            if not valid_numbers and answer.strip() and evidence:
                # Do not replace an already streamed, substantive answer just because
                # the model omitted citation markers. Attach the retrieved evidence
                # explicitly so the reader can still inspect the grounding material.
                valid_numbers = list(range(1, len(evidence) + 1))
                references = " ".join(f"[{number}]" for number in valid_numbers)
                answer = f"{answer.rstrip()}\n\n参考史料：{references}"
                logger.warning(
                    "[业务问史] 回答未带引用编号，已附加全部检索证据：任务=%s，候选数=%d",
                    run_id, len(evidence),
                )
            elif len(valid_numbers) != len(numbers):
                logger.warning(
                    "[业务问史] 已忽略越界引用编号：任务=%s，原编号=%s，有效编号=%s",
                    run_id, numbers, valid_numbers,
                )

            if not answer.strip() or not valid_numbers:
                logger.warning("[业务问史] 回答或引用无效，改为依据不足：任务=%s，原回答=%r", run_id, answer)
                update(run_id, attempt, "completed", answer=INSUFFICIENT)
                return

            citations = [{"number": n, "source": evidence[n-1]} for n in valid_numbers]
            logger.info("[业务问史] 问答完成：任务=%s，最终回答=%r，引用段落ID=%s", run_id, answer, [item["source"]["passage_id"] for item in citations])
            update(run_id, attempt, "completed", answer=answer, citations=citations)
    except Exception:
        logger.exception("[业务问史] 任务处理失败：任务=%s，问题=%r", run_id, question)
        update(run_id, attempt, "failed", answer=None, error="问史 AI 服务暂时不可用，请稍后重试。")


def dispatch_loop() -> None:
    while True:
        try:
            task = claim()
            if task:
                process(task)
            else:
                time.sleep(1)
        except Exception:
            logger.exception("[业务问史] 调度循环异常，2秒后重试")
            time.sleep(2)


def start_dispatcher() -> None:
    threading.Thread(target=dispatch_loop, name="ask-dispatcher", daemon=True).start()
    logger.info("[业务问史] 调度线程已启动，等待问史任务")
