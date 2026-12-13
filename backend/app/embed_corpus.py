import argparse
import logging
from itertools import batched
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from app.core.db import engine
from app.corpus.embeddings import (
    DIMENSIONS,
    ENCODER_NAME,
    MODEL_NAME,
    CorpusEmbedding,
    nearest_chunks,
    split_passage,
)
from app.corpus.models import CorpusPassage, CorpusVersion

if TYPE_CHECKING:
    from fastembed import TextEmbedding

logger = logging.getLogger(__name__)


def book_versions(session: Session) -> list[CorpusVersion]:
    versions = list(
        session.exec(
            select(CorpusVersion)
            .where(
                CorpusVersion.work == "三国志",
                col(CorpusVersion.parent_id).is_(None),
                col(CorpusVersion.scope).endswith(" · 简体转换"),
            )
            .order_by(col(CorpusVersion.volume))
        )
    )
    if [version.volume for version in versions] != list(range(1, 66)):
        raise ValueError(
            "Expected exactly one full-book import for each of volumes 1–65"
        )
    return versions


def missing_chunks(session: Session, version_id: UUID) -> list[tuple[UUID, int, str, str]]:
    version = session.get(CorpusVersion, version_id)
    if version is None:
        raise ValueError(f"Unknown corpus version: {version_id}")
    passages = list(
        session.exec(
            select(CorpusPassage)
            .where(CorpusPassage.version_id == version_id)
            .order_by(col(CorpusPassage.sequence))
        )
    )
    existing = set(
        session.exec(
            select(CorpusEmbedding.passage_id, CorpusEmbedding.chunk_index)
            .join(
                CorpusPassage, col(CorpusPassage.id) == col(CorpusEmbedding.passage_id)
            )
            .where(
                CorpusPassage.version_id == version_id,
                CorpusEmbedding.model == MODEL_NAME,
            )
        )
    )
    return [
        (passage.id, index, chunk,
         f"《{version.work}·{version.chapter}》 卷{version.volume} "
         f"{'陈寿正文' if passage.kind == 'main_text' else '裴松之注'}。正文：{chunk}")
        for passage in passages
        for index, chunk in enumerate(split_passage(passage.text), start=1)
        if (passage.id, index) not in existing
    ]


def embed_version(encoder: TextEmbedding, version_id: UUID) -> int:
    with Session(engine) as session:
        missing = missing_chunks(session, version_id)
    for batch in batched(missing, 32, strict=False):
        inputs = [context for _, _, _, context in batch]
        vectors = encoder.passage_embed(inputs, batch_size=32)
        rows = []
        for (passage_id, index, chunk, _), vector in zip(batch, vectors, strict=True):
            if len(vector) != DIMENSIONS:
                raise ValueError(f"Expected {DIMENSIONS} dimensions")
            rows.append(
                {
                    "passage_id": passage_id,
                    "model": MODEL_NAME,
                    "chunk_index": index,
                    "text": chunk,
                    "embedding": vector.tolist(),
                }
            )
        with Session(engine) as session:
            session.execute(insert(CorpusEmbedding).on_conflict_do_nothing(), rows)
            session.commit()
    return len(missing)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Embed the complete annotated Sanguozhi"
    )
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument(
        "--probe", help="Search the local index, including unpublished data"
    )
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")

    from fastembed import TextEmbedding

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    encoder = TextEmbedding(ENCODER_NAME, threads=args.threads)
    with Session(engine) as session:
        versions = book_versions(session)

    processed = 0
    for version in versions:
        added = embed_version(encoder, version.id)
        processed += added
        if added:
            logger.info("Volume %s: %s chunks processed", version.volume, added)

    with Session(engine) as session:
        version_ids = [version.id for version in versions]
        total = session.exec(
            select(func.count())
            .select_from(CorpusEmbedding)
            .join(
                CorpusPassage, col(CorpusPassage.id) == col(CorpusEmbedding.passage_id)
            )
            .where(
                col(CorpusPassage.version_id).in_(version_ids),
                CorpusEmbedding.model == MODEL_NAME,
            )
        ).one()
        logger.info(
            "Volumes: %s; total vectors: %s; processed this run: %s",
            len(versions),
            total,
            processed,
        )
        if args.probe:
            encoding = next(encoder.query_embed(args.probe)).tolist()
            volume_by_version = {version.id: version.volume for version in versions}
            for _, passage, distance in nearest_chunks(
                session, version_ids=version_ids, embedding=encoding, limit=5
            ):
                logger.info(
                    "Volume %s | passage %s | %s | cosine distance %.4f",
                    volume_by_version[passage.version_id],
                    passage.sequence,
                    passage.kind,
                    distance,
                )


if __name__ == "__main__":
    main()
