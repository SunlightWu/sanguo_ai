import logging

from sqlmodel import Session, col, select

from app.ask.models import AskRun, AskSession, now, record_status
from app.corpus.search import published_version_ids

logger = logging.getLogger("uvicorn.error.ask.business")


class SubmissionConflict(Exception):
    """The submitted question cannot be queued in the current state."""


def queue_question(session: Session, conversation: AskSession, question: str) -> AskRun:
    """在调用方持有会话行锁的事务内创建问史任务。"""
    session_id = conversation.id
    active = session.exec(
        select(AskRun.id)
        .where(
            AskRun.session_id == session_id,
            col(AskRun.status).in_(["queued", "retrieving", "answering"]),
        )
        .limit(1)
    ).first()
    if active is not None:
        logger.info(
            "[业务问史] 拒绝重复提交：会话=%s，正在处理的任务=%s", session_id, active
        )
        raise SubmissionConflict("请等待当前问题处理完成")
    # 提交时固定史料版本。即使排队期间有新版本发布，任务仍检索原先选定的版本。
    version_ids = published_version_ids(session)
    if not version_ids:
        logger.info("[业务问史] 无已发布史料：会话=%s", session_id)
        raise SubmissionConflict("暂无已发布史料")
    if conversation.title == "新会话":
        conversation.title = question[:48]
    conversation.updated_at = now()
    run = AskRun(
        session_id=session_id,
        question=question,
        version_ids=[str(v) for v in version_ids],
    )
    session.add(run)
    session.flush()
    record_status(session, run, "queued")
    session.commit()
    logger.info(
        "[业务问史] 问题已入队：任务=%s，会话=%s，已发布版本数=%d，版本ID=%s",
        run.id,
        session_id,
        len(version_ids),
        [str(value) for value in version_ids],
    )
    return run
