"""Add Google Drive credentials and asset metadata.

Revision ID: 20261120_drive
Revises:
"""

from alembic import op
import sqlalchemy as sa

revision = "20261120_drive"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("google_refresh_token", sa.String(500), nullable=True))
    op.add_column("assets", sa.Column("drive_file_id", sa.String(255), nullable=True))
    op.add_column("assets", sa.Column("file_name", sa.String(255), nullable=True))
    op.add_column("assets", sa.Column("file_size_bytes", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "file_size_bytes")
    op.drop_column("assets", "file_name")
    op.drop_column("assets", "drive_file_id")
    op.drop_column("users", "google_refresh_token")
