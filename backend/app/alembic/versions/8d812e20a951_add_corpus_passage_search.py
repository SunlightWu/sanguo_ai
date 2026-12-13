"""Index corpus passage text for keyword retrieval."""

from alembic import op

revision = "8d812e20a951"
down_revision = "9162f56669d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX ix_corpus_passage_text_trgm ON corpus_passage "
        "USING gin (text gin_trgm_ops)"
    )


def downgrade() -> None:
    op.drop_index("ix_corpus_passage_text_trgm", table_name="corpus_passage")
