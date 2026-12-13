import uuid
from typing import Literal

from sqlalchemy import case, or_
from sqlmodel import Session, SQLModel, col, select

from app.corpus.models import CorpusPassage, CorpusPublication, CorpusVersion


class SourcePassage(SQLModel):
    passage_id: uuid.UUID
    version_id: uuid.UUID
    work: str
    volume: int
    chapter: str
    sequence: int
    kind: str
    text: str

    @classmethod
    def from_rows(cls, passage: CorpusPassage, version: CorpusVersion) -> SourcePassage:
        return cls(
            passage_id=passage.id,
            version_id=version.id,
            work=version.work,
            volume=version.volume,
            chapter=version.chapter,
            sequence=passage.sequence,
            kind=passage.kind,
            text=passage.text,
        )


def published_passage(
    session: Session, version_id: uuid.UUID, passage_id: uuid.UUID
) -> SourcePassage | None:
    # 历史引用按原版本查询，切换当前发布指针后仍可回查。
    result = session.exec(
        select(CorpusPassage, CorpusVersion)
        .join(CorpusVersion, col(CorpusVersion.id) == col(CorpusPassage.version_id))
        .where(
            CorpusVersion.status == "published",
            CorpusPassage.version_id == version_id,
            CorpusPassage.id == passage_id,
        )
    ).one_or_none()
    return SourcePassage.from_rows(*result) if result else None


def published_version_ids(session: Session) -> list[uuid.UUID]:
    return list(
        session.exec(
            select(CorpusPublication.version_id)
            .join(
                CorpusVersion,
                col(CorpusVersion.id) == col(CorpusPublication.version_id),
            )
            .where(CorpusVersion.status == "published")
            .order_by(col(CorpusPublication.work), col(CorpusPublication.volume))
        )
    )


def search_passages(
    session: Session,
    *,
    version_ids: list[uuid.UUID],
    keywords: str,
    limit: int,
    kind: Literal["main_text", "pei_annotation"] | None = None,
) -> list[SourcePassage]:
    terms = list(dict.fromkeys(keywords.split()))
    if not version_ids or not terms:
        return []

    text = col(CorpusPassage.text)
    matches = [text.contains(term, autoescape=True) for term in terms]
    coverage = sum(case((match, 1), else_=0) for match in matches)
    statement = (
        select(CorpusPassage, CorpusVersion)
        .join(CorpusVersion, col(CorpusVersion.id) == col(CorpusPassage.version_id))
        .where(
            col(CorpusPassage.version_id).in_(version_ids),
            CorpusVersion.status == "published",
            or_(*matches),
        )
        .order_by(
            case((text.contains(" ".join(terms), autoescape=True), 1), else_=0).desc(),
            coverage.desc(),
            col(CorpusVersion.work),
            col(CorpusVersion.volume),
            col(CorpusPassage.sequence),
            col(CorpusPassage.id),
        )
        .limit(limit)
    )
    if kind is not None:
        statement = statement.where(CorpusPassage.kind == kind)

    return [SourcePassage.from_rows(*row) for row in session.exec(statement)]
