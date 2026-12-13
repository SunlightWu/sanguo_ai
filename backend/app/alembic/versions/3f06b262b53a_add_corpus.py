"""Add corpus snapshots and passages."""

import sqlalchemy as sa
from alembic import op

revision = "3f06b262b53a"
down_revision = "fe56fa70289e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "corpus_version",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("work", sa.String(), nullable=False),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("volume", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(), nullable=False),
        sa.Column("chapter", sa.String(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=False),
        sa.Column("scope", sa.String(), nullable=False),
    )
    op.create_table(
        "corpus_passage",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "version_id", sa.Uuid(), sa.ForeignKey("corpus_version.id"), nullable=False
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.UniqueConstraint("version_id", "sequence"),
    )


def downgrade() -> None:
    op.drop_table("corpus_passage")
    op.drop_table("corpus_version")
