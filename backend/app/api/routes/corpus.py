import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, StringConstraints
from sqlalchemy import func, or_, update
from sqlmodel import SQLModel, col, select

from app.api.deps import CurrentUser, SessionDep
from app.corpus.models import (
    CorpusAudit,
    CorpusPassage,
    CorpusPublication,
    CorpusSuggestion,
    CorpusVersion,
)
from app.corpus.search import (
    SourcePassage,
    published_passage,
    published_version_ids,
    search_passages,
)
from app.models import User

router = APIRouter(
    prefix="/corpus",
    tags=["corpus"],
)


class CorpusVersionPublic(SQLModel):
    id: uuid.UUID
    work: str
    author: str
    volume: int
    section: str
    chapter: str
    source_url: str
    scope: str
    status: str
    parent_id: uuid.UUID | None
    is_current: bool = False
    quick_edit: bool
    next_correction_id: uuid.UUID | None
    pending_suggestions: int = 0


class CorpusPassagePublic(SQLModel):
    id: uuid.UUID
    sequence: int
    kind: str
    text: str


def readable_versions(user: User):
    statement = select(CorpusVersion)
    if user.is_superuser or user.corpus_role in ("editor", "reviewer"):
        return statement
    return statement.where(
        or_(col(CorpusVersion.parent_id).is_(None), CorpusVersion.status == "published")
    )


@router.get("/")
def list_versions(session: SessionDep, user: CurrentUser) -> list[CorpusVersionPublic]:
    current = set(session.exec(select(CorpusPublication.version_id)).all())
    pending = {}
    if user.is_superuser or user.corpus_role == "reviewer":
        pending = dict(
            session.exec(
                select(CorpusSuggestion.version_id, func.count())
                .where(CorpusSuggestion.status == "pending")
                .group_by(col(CorpusSuggestion.version_id))
            ).all()
        )
    versions = session.exec(
        readable_versions(user).order_by(
            col(CorpusVersion.volume), col(CorpusVersion.chapter), col(CorpusVersion.id)
        )
    )
    return [
        CorpusVersionPublic.model_validate(
            version,
            update={
                "is_current": version.id in current,
                "pending_suggestions": pending.get(version.id, 0),
            },
        )
        for version in versions
    ]


@router.get("/search")
def search_corpus(
    session: SessionDep,
    _user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=160, pattern=r"\S")],
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
    kind: Literal["main_text", "pei_annotation"] | None = None,
) -> list[SourcePassage]:
    return search_passages(
        session,
        version_ids=published_version_ids(session),
        keywords=q,
        limit=limit,
        kind=kind,
    )


@router.get("/{version_id}/passages/{passage_id}")
def read_citation(
    session: SessionDep,
    _user: CurrentUser,
    version_id: uuid.UUID,
    passage_id: uuid.UUID,
) -> SourcePassage:
    passage = published_passage(session, version_id, passage_id)
    if passage is None:
        raise HTTPException(status_code=404, detail="已发布史料引用不存在")
    return passage


@router.get("/{version_id}/passages")
def list_passages(
    session: SessionDep, user: CurrentUser, version_id: uuid.UUID
) -> list[CorpusPassagePublic]:
    visible_version = session.exec(
        readable_versions(user).where(CorpusVersion.id == version_id)
    ).first()
    if visible_version is None:
        raise HTTPException(status_code=404, detail="史料版本不存在")
    passages = session.exec(
        select(CorpusPassage)
        .where(CorpusPassage.version_id == version_id)
        .order_by(col(CorpusPassage.sequence))
    )
    return [CorpusPassagePublic.model_validate(passage) for passage in passages]


class Change(BaseModel):
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class PassageChange(Change):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class AuditEntry(SQLModel):
    actor_id: uuid.UUID
    action: str
    reason: str
    sequence: int | None
    created_at: datetime


def require_role(user: User, *roles: str) -> None:
    if not user.is_superuser and user.corpus_role not in roles:
        raise HTTPException(status_code=403, detail="没有执行此史料操作的权限")


def lock_version(session: SessionDep, version_id: uuid.UUID) -> CorpusVersion:
    version = session.exec(
        select(CorpusVersion).where(CorpusVersion.id == version_id).with_for_update()
    ).one_or_none()
    if version is None:
        raise HTTPException(status_code=404, detail="史料版本不存在")
    return version


@router.get("/{version_id}/audit")
def list_audit(
    session: SessionDep, user: CurrentUser, version_id: uuid.UUID
) -> list[AuditEntry]:
    require_role(user, "editor", "reviewer")
    entries = session.exec(
        select(CorpusAudit)
        .where(CorpusAudit.version_id == version_id)
        .order_by(col(CorpusAudit.id).desc())
    )
    return [AuditEntry.model_validate(entry) for entry in entries]


def copy_revision(
    session: SessionDep, source: CorpusVersion, *, quick_edit: bool = False
) -> CorpusVersion:
    version = CorpusVersion.model_validate(
        source,
        update={
            "id": uuid.uuid4(),
            "content_hash": uuid.uuid4().hex,
            "parent_id": source.id,
            "status": "draft",
            "quick_edit": quick_edit,
            "next_correction_id": None,
        },
    )
    session.add(version)
    session.flush()
    passages = session.exec(
        select(CorpusPassage).where(CorpusPassage.version_id == source.id)
    )
    session.add_all(
        CorpusPassage(
            version_id=version.id, sequence=p.sequence, kind=p.kind, text=p.text
        )
        for p in passages
    )
    session.flush()
    return version


@router.post("/{version_id}/revisions", status_code=201)
def create_revision(
    session: SessionDep, user: CurrentUser, version_id: uuid.UUID, change: Change
) -> CorpusVersionPublic:
    require_role(user, "editor")
    version = copy_revision(session, lock_version(session, version_id))
    session.add(
        CorpusAudit(
            version_id=version.id,
            actor_id=user.id,
            action="revise",
            reason=change.reason,
        )
    )
    session.commit()
    return CorpusVersionPublic.model_validate(version)


@router.patch("/{version_id}/passages/{sequence}")
def edit_passage(
    session: SessionDep,
    user: CurrentUser,
    version_id: uuid.UUID,
    sequence: int,
    change: PassageChange,
) -> CorpusPassagePublic:
    require_role(user, "editor")
    version = lock_version(session, version_id)
    if (
        version.status != "draft"
        or version.parent_id is None
        or version.quick_edit
        or version.next_correction_id
    ):
        raise HTTPException(status_code=409, detail="请先创建修订草稿")
    passage = session.exec(
        select(CorpusPassage).where(
            CorpusPassage.version_id == version.id, CorpusPassage.sequence == sequence
        )
    ).one_or_none()
    if passage is None:
        raise HTTPException(status_code=404, detail="段落不存在")
    passage.text = change.text
    session.add(
        CorpusAudit(
            version_id=version.id,
            actor_id=user.id,
            action="edit",
            reason=change.reason,
            sequence=sequence,
        )
    )
    session.commit()
    return CorpusPassagePublic.model_validate(passage)


WorkflowAction = Literal["submit", "approve", "reject", "publish", "rollback"]

TRANSITIONS = {
    "submit": ("draft", "in_review", ("editor",)),
    "approve": ("in_review", "approved", ("reviewer",)),
    "reject": ("in_review", "draft", ("reviewer",)),
    "publish": ("approved", "published", ()),
    "rollback": ("published", "published", ()),
}


@router.post("/{version_id}/workflow/{action}")
def change_status(
    session: SessionDep,
    user: CurrentUser,
    version_id: uuid.UUID,
    action: WorkflowAction,
    change: Change,
) -> CorpusVersionPublic:
    starting, target, roles = TRANSITIONS[action]
    require_role(user, *roles)
    version = lock_version(session, version_id)
    if version.status != starting:
        raise HTTPException(status_code=409, detail="当前版本状态不支持此操作")
    if (
        action == "submit"
        and session.exec(
            select(CorpusSuggestion.id)
            .where(
                CorpusSuggestion.version_id == version.id,
                CorpusSuggestion.status == "pending",
            )
            .limit(1)
        ).first()
        is not None
    ):
        raise HTTPException(status_code=409, detail="请先处理该卷的待审核校勘")
    is_current = target == "published"
    if is_current:
        # 按作品和卷号串行更新发布指针，避免同卷的发布与回滚互相覆盖。
        session.execute(
            select(
                func.pg_advisory_xact_lock(func.hashtext(version.work), version.volume)
            )
        )
        key = (version.work, version.volume)
        publication = session.get(CorpusPublication, key)
        if action == "rollback" and (
            publication is None or publication.version_id == version.id
        ):
            raise HTTPException(status_code=409, detail="请选择该卷的历史发布版本")
        if publication is None:
            session.add(
                CorpusPublication(
                    work=version.work, volume=version.volume, version_id=version.id
                )
            )
        else:
            publication.version_id = version.id
    version.status = target
    session.add(
        CorpusAudit(
            version_id=version.id, actor_id=user.id, action=action, reason=change.reason
        )
    )
    session.commit()
    return CorpusVersionPublic.model_validate(
        version, update={"is_current": is_current}
    )


class QuickChange(PassageChange):
    base_text: str


class SuggestionPublic(SQLModel):
    id: uuid.UUID
    sequence: int
    author_name: str
    base_text: str
    text: str
    reason: str
    created_at: datetime


class SuggestionDecision(BaseModel):
    approve: bool
    expected_text: str | None = None


def latest_correction(session: SessionDep, version_id: uuid.UUID) -> CorpusVersion:
    version = lock_version(session, version_id)
    while version.next_correction_id is not None:
        version = lock_version(session, version.next_correction_id)
    return version


def apply_correction(
    session: SessionDep, source: CorpusVersion, sequence: int, text: str
) -> CorpusVersion:
    version = copy_revision(session, source, quick_edit=True)
    find_passage(session, version.id, sequence).text = text
    source.next_correction_id = version.id
    session.flush()
    session.execute(
        update(CorpusSuggestion)
        .where(
            CorpusSuggestion.version_id == source.id,
            CorpusSuggestion.status == "pending",
        )
        .values(version_id=version.id)
    )
    return version


def find_passage(
    session: SessionDep, version_id: uuid.UUID, sequence: int
) -> CorpusPassage:
    passage = session.exec(
        select(CorpusPassage).where(
            CorpusPassage.version_id == version_id, CorpusPassage.sequence == sequence
        )
    ).one_or_none()
    if passage is None:
        raise HTTPException(status_code=404, detail="段落不存在")
    return passage


@router.post("/{version_id}/passages/{sequence}/corrections")
def correct_passage(
    session: SessionDep,
    user: CurrentUser,
    version_id: uuid.UUID,
    sequence: int,
    change: QuickChange,
) -> CorpusVersionPublic:
    require_role(user, "editor")
    version = latest_correction(session, version_id)
    passage = find_passage(session, version.id, sequence)
    if passage.text != change.base_text:
        raise HTTPException(
            status_code=409, detail="这段文字已更新，请打开最新校勘版本后重新提交"
        )
    if passage.text == change.text:
        raise HTTPException(status_code=409, detail="这段文字没有变化")
    if user.is_superuser:
        version = apply_correction(session, version, sequence, change.text)
        action = "edit"
    else:
        session.add(
            CorpusSuggestion(
                version_id=version.id,
                sequence=sequence,
                author_id=user.id,
                author_name=user.full_name or user.email,
                base_text=change.base_text,
                text=change.text,
                reason=change.reason,
            )
        )
        action = "suggest"
    session.add(
        CorpusAudit(
            version_id=version.id,
            actor_id=user.id,
            action=action,
            reason=change.reason,
            sequence=sequence,
        )
    )
    session.commit()
    return CorpusVersionPublic.model_validate(version)


@router.get("/{version_id}/suggestions")
def list_suggestions(
    session: SessionDep, user: CurrentUser, version_id: uuid.UUID
) -> list[SuggestionPublic]:
    require_role(user, "reviewer")
    suggestions = session.exec(
        select(CorpusSuggestion)
        .where(
            CorpusSuggestion.version_id == version_id,
            CorpusSuggestion.status == "pending",
        )
        .order_by(col(CorpusSuggestion.created_at), col(CorpusSuggestion.id))
    )
    return [SuggestionPublic.model_validate(item) for item in suggestions]


@router.post("/{version_id}/suggestions/{suggestion_id}/decision")
def decide_suggestion(
    session: SessionDep,
    user: CurrentUser,
    version_id: uuid.UUID,
    suggestion_id: uuid.UUID,
    decision: SuggestionDecision,
) -> CorpusVersionPublic:
    require_role(user, "reviewer")
    version = latest_correction(session, version_id)
    suggestion = session.get(CorpusSuggestion, suggestion_id)
    if suggestion is None:
        raise HTTPException(status_code=404, detail="校勘建议不存在")
    if suggestion.status != "pending":
        raise HTTPException(status_code=409, detail="这条建议已处理")
    if suggestion.version_id != version.id:
        raise HTTPException(status_code=404, detail="校勘建议不存在")
    passage = find_passage(session, version.id, suggestion.sequence)
    if decision.approve and passage.text != decision.expected_text:
        raise HTTPException(
            status_code=409, detail="段落已更新，请打开最新校勘版本后审核"
        )
    suggestion.status = "approved" if decision.approve else "rejected"
    if decision.approve and suggestion.text != passage.text:
        version = apply_correction(
            session, version, suggestion.sequence, suggestion.text
        )
    session.add(
        CorpusAudit(
            version_id=version.id,
            actor_id=user.id,
            sequence=suggestion.sequence,
            action="accept_suggestion" if decision.approve else "reject_suggestion",
            reason=f"{suggestion.author_name}（{suggestion.id}）：{suggestion.reason}",
        )
    )
    session.commit()
    return CorpusVersionPublic.model_validate(version)
