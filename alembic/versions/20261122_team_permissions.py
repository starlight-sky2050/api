"""Seed fine-grained team permissions without promoting legacy admins.

Revision ID: 20261122_team_permissions
Revises: 20261121_download
"""

from alembic import op

revision = "20261122_team_permissions"
down_revision = "20261121_download"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO permissions (pcode) VALUES "
        "('asset:download'), ('asset:upload'), ('asset:delete'), ('team:sub_admin') "
        "ON CONFLICT (pcode) DO NOTHING"
    )
    op.execute(
        "INSERT INTO user_team_permissions (uid, tid, pid) "
        "SELECT utp.uid, utp.tid, new.pid FROM user_team_permissions utp "
        "JOIN permissions old ON old.pid = utp.pid "
        "JOIN permissions new ON new.pcode = 'asset:download' "
        "WHERE old.pcode = 'asset_download' ON CONFLICT (uid, tid, pid) DO NOTHING"
    )


def downgrade() -> None:
    # Keep permission assignments intact.
    pass
