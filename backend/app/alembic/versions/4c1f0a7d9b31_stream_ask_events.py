"""stream ask answer deltas; preserve existing local revision identifier

Revision ID: 4c1f0a7d9b31
Revises: 2a9533695bde
"""
import sqlalchemy as sa
from alembic import op

revision = "4c1f0a7d9b31"
down_revision = "2a9533695bde"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ask_event", sa.Column("delta", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("ask_event", "delta")
