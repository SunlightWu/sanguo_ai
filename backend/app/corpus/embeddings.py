import re
import uuid
from collections.abc import Iterator

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, ForeignKey
from sqlmodel import Field, Session, SQLModel, col, select

from app.corpus.models import CorpusPassage

ENCODER_NAME = "BAAI/bge-small-zh-v1.5"
MODEL_NAME = f"{ENCODER_NAME}/context-v1"
DIMENSIONS = 512
CHUNK_LENGTH = 384
CHUNK_OVERLAP = 48


class CorpusEmbedding(SQLModel, table=True):
    __tablename__ = "corpus_embedding"

    passage_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("corpus_passage.id", ondelete="CASCADE"), primary_key=True
        )
    )
    model: str = Field(primary_key=True)
    chunk_index: int = Field(primary_key=True)
    text: str
    embedding: list[float] = Field(sa_type=Vector(DIMENSIONS))


def split_passage(text: str) -> Iterator[str]:
    start = 0
    while start < len(text):
        stop = min(start + CHUNK_LENGTH, len(text))
        if stop < len(text):
            tail_start = max(start, stop - 96)
            breaks = list(re.finditer(r"[。！？；\n]", text[tail_start:stop]))
            if breaks:
                stop = tail_start + breaks[-1].end()
        chunk = text[start:stop].strip()
        if chunk:
            yield chunk
        if stop == len(text):
            break
        start = stop - CHUNK_OVERLAP


def nearest_chunks(
    session: Session,
    *,
    version_ids: list[uuid.UUID],
    embedding: list[float],
    limit: int = 10,
) -> list[tuple[CorpusEmbedding, CorpusPassage, float]]:
    if not version_ids:
        return []
    distance = col(CorpusEmbedding.embedding).cosine_distance(embedding)
    return list(
        session.exec(
            select(CorpusEmbedding, CorpusPassage, distance)
            .join(
                CorpusPassage, col(CorpusPassage.id) == col(CorpusEmbedding.passage_id)
            )
            .where(
                CorpusEmbedding.model == MODEL_NAME,
                col(CorpusPassage.version_id).in_(version_ids),
            )
            .order_by(distance, col(CorpusPassage.id), col(CorpusEmbedding.chunk_index))
            .limit(limit)
        )
    )
