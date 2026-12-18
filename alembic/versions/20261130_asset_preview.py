"""Add an object key for sanitized model previews.

Revision ID: 20261130_preview
Revises: 20261130_drop_views
"""

from alembic import op
import sqlalchemy as sa

revision = "20261130_preview"
down_revision = "20261130_drop_views"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assets", sa.Column("preview_object_key", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "preview_object_key")
