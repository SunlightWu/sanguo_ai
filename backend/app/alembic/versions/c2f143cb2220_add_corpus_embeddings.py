"""Store corpus chunk embeddings in pgvector."""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "c2f143cb2220"
down_revision = "8d812e20a951"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "corpus_embedding",
        sa.Column("passage_id", sa.Uuid(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("embedding", Vector(512), nullable=False),
        sa.ForeignKeyConstraint(
            ["passage_id"], ["corpus_passage.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("passage_id", "model", "chunk_index"),
    )


def downgrade() -> None:
    op.drop_table("corpus_embedding")
