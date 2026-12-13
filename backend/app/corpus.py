import hashlib
import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, HttpUrl, model_validator
from pydantic import Field as InputField
from sqlalchemy import Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Field, Session, SQLModel


class PassageInput(BaseModel):
    sequence: int = InputField(gt=0)
    kind: Literal["main_text", "pei_annotation"]
    text: str = InputField(min_length=1)


class CorpusInput(BaseModel):
    work: str
    author: str
    volume: int = InputField(gt=0)
    section: str
    chapter: str
    source_url: HttpUrl
    scope: str
    passages: list[PassageInput] = InputField(min_length=1)

    @model_validator(mode="after")
    def validate_passages(self) -> CorpusInput:
        sequences = {passage.sequence for passage in self.passages}
        if len(sequences) != len(self.passages):
            raise ValueError("Duplicate passage sequence")
        if any(not passage.text.strip() for passage in self.passages):
            raise ValueError("Blank passage")
        return self


class CorpusVersion(SQLModel, table=True):
    __tablename__ = "corpus_version"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    content_hash: str = Field(unique=True, max_length=64)
    work: str
    author: str
    volume: int
    section: str
    chapter: str
    source_url: str
    scope: str
    status: str = Field(default="draft", sa_column_kwargs={"server_default": "draft"})
    parent_id: uuid.UUID | None = Field(default=None, foreign_key="corpus_version.id")
    next_correction_id: uuid.UUID | None = Field(
        default=None, foreign_key="corpus_version.id"
    )
    quick_edit: bool = Field(
        default=False, sa_column_kwargs={"server_default": "false"}
    )


class CorpusPublication(SQLModel, table=True):
    __tablename__ = "corpus_publication"

    work: str = Field(primary_key=True)
    volume: int = Field(primary_key=True)
    version_id: uuid.UUID = Field(foreign_key="corpus_version.id")


class CorpusAudit(SQLModel, table=True):
    __tablename__ = "corpus_audit"

    id: int | None = Field(default=None, primary_key=True)
    version_id: uuid.UUID = Field(foreign_key="corpus_version.id", index=True)
    actor_id: uuid.UUID
    action: str
    reason: str
    sequence: int | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CorpusPassage(SQLModel, table=True):
    __tablename__ = "corpus_passage"
    __table_args__ = (
        UniqueConstraint("version_id", "sequence"),
        Index(
            "ix_corpus_passage_text_trgm",
            "text",
            postgresql_using="gin",
            postgresql_ops={"text": "gin_trgm_ops"},
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    version_id: uuid.UUID = Field(foreign_key="corpus_version.id")
    sequence: int
    kind: str
    text: str


class CorpusSuggestion(SQLModel, table=True):
    __tablename__ = "corpus_suggestion"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    version_id: uuid.UUID = Field(foreign_key="corpus_version.id", index=True)
    sequence: int
    author_id: uuid.UUID
    author_name: str
    base_text: str
    text: str
    reason: str
    status: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def import_corpus(session: Session, source: CorpusInput) -> bool:
    normalized = source.model_copy(
        update={
            "passages": sorted(source.passages, key=lambda passage: passage.sequence)
        }
    )
    fingerprint = hashlib.sha256(normalized.model_dump_json().encode()).hexdigest()
    version_id = uuid.uuid4()
    statement = (
        insert(CorpusVersion)
        .values(
            id=version_id,
            content_hash=fingerprint,
            **source.model_dump(mode="json", exclude={"passages"}),
        )
        .on_conflict_do_nothing(index_elements=["content_hash"])
        .returning(CorpusVersion.id)
    )
    if session.scalar(statement) is None:
        return False

    session.add_all(
        CorpusPassage(version_id=version_id, **passage.model_dump())
        for passage in normalized.passages
    )
    return True
