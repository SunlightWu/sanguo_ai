import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Index, text
from sqlmodel import Field, Session, SQLModel


def now() -> datetime:
    return datetime.now(UTC)


class AskSession(SQLModel, table=True):
    __tablename__ = "ask_session"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    title: str = Field(default="新会话", max_length=80)
    updated_at: datetime = Field(
        default_factory=now, sa_type=DateTime(timezone=True), index=True
    )


class AskRun(SQLModel, table=True):
    __tablename__ = "ask_run"
    __table_args__ = (
        Index(
            "ix_ask_run_active_session",
            "session_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'retrieving', 'answering')"),
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    session_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("ask_session.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    question: str
    version_ids: list[str] = Field(sa_column=Column(JSON, nullable=False))
    status: str = Field(default="queued", index=True)
    answer: str | None = None
    citations: list[dict] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    error: str | None = None
    attempt: int = 0
    lease_until: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=now, sa_type=DateTime(timezone=True))


class AskEvent(SQLModel, table=True):
    __tablename__ = "ask_event"

    id: int | None = Field(default=None, primary_key=True)
    run_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("ask_run.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    status: str
    delta: str | None = None


TERMINAL = {"completed", "failed"}


def record_status(session: Session, run: AskRun, status: str) -> None:
    run.status = status
    session.add(AskEvent(run_id=run.id, status=status))
