"""Add an object key for asset thumbnails.

Revision ID: 20261205_thumbnail
Revises: 20261204_user_tags
"""

from alembic import op
import sqlalchemy as sa

revision = "20261205_thumbnail"
down_revision = "20261204_user_tags"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assets", sa.Column("thumbnail_object_key", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "thumbnail_object_key")
