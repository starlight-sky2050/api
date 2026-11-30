"""Add triangle count to assets.

Revision ID: 20261121_tri
Revises: 20261120_drive
"""

from alembic import op
import sqlalchemy as sa

revision = "20261121_tri"
down_revision = "20261120_drive"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "assets",
        sa.Column("tri_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("assets", "tri_count")
