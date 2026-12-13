import uuid
from datetime import UTC, datetime

from sqlalchemy import Index, UniqueConstraint
from sqlmodel import Field, SQLModel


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
