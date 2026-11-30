"""Register system team permission codes.

Revision ID: 20261121_download
Revises: 20261121_tri
"""

from alembic import op

revision = "20261121_download"
down_revision = "20261121_tri"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO permissions (pcode) VALUES ('team_admin'), ('asset_download') "
        "ON CONFLICT (pcode) DO NOTHING"
    )


def downgrade() -> None:
    # Keep permission assignments intact when rolling back application code.
    pass
