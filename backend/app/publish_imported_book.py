import logging

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.config import settings
from app.core.db import engine
from app.corpus.models import CorpusAudit, CorpusPublication, CorpusVersion
from app.embed_corpus import book_versions, missing_chunks
from app.models import User

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with Session(engine) as session:
        actor = session.exec(
            select(User).where(User.email == settings.FIRST_SUPERUSER)
        ).one()
        if not actor.is_active or not actor.is_superuser:
            raise ValueError(
                "An active initial administrator is required for the publication audit."
            )

        initial_versions = book_versions(session)
        published = 0
        for imported in initial_versions:
            version = session.exec(
                select(CorpusVersion)
                .where(CorpusVersion.id == imported.id)
                .with_for_update()
            ).one()
            session.execute(
                select(
                    func.pg_advisory_xact_lock(
                        func.hashtext(version.work), version.volume
                    )
                )
            )
            key = version.work, version.volume
            if session.get(CorpusPublication, key) is not None:
                continue
            if missing_chunks(session, version.id):
                raise ValueError(f"Volume {version.volume} has missing vector chunks.")
            version.status = "published"
            session.add(
                CorpusPublication(
                    work=version.work, volume=version.volume, version_id=version.id
                )
            )
            session.add(
                CorpusAudit(
                    version_id=version.id,
                    actor_id=actor.id,
                    action="publish",
                    reason="首批全书发布，采用已完成向量化的导入原文版本。",
                )
            )
            published += 1
        session.commit()
        logger.info(
            "Published %s of 65 volumes; retained %s existing releases.",
            published,
            65 - published,
        )


if __name__ == "__main__":
    main()
