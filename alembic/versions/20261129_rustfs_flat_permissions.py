"""Replace Drive storage and flatten team permissions.

Revision ID: 20261129_rustfs
Revises: 20261122_team_permissions
"""

from alembic import op
import sqlalchemy as sa

revision = "20261129_rustfs"
down_revision = "20261122_team_permissions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.rename_table("user_teams", "user_team")
    for column in ("is_sub_admin", "can_download", "can_upload", "can_delete"):
        op.add_column(
            "user_team",
            sa.Column(column, sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
    op.execute(
        """
        UPDATE user_team AS ut SET
            is_sub_admin = EXISTS (
                SELECT 1 FROM user_team_permissions p JOIN permissions d ON d.pid = p.pid
                WHERE p.uid = ut.uid AND p.tid = ut.tid AND d.pcode = 'team:sub_admin'),
            can_download = EXISTS (
                SELECT 1 FROM user_team_permissions p JOIN permissions d ON d.pid = p.pid
                WHERE p.uid = ut.uid AND p.tid = ut.tid
                AND d.pcode IN ('asset:download', 'asset_download', 'team:sub_admin')),
            can_upload = EXISTS (
                SELECT 1 FROM user_team_permissions p JOIN permissions d ON d.pid = p.pid
                WHERE p.uid = ut.uid AND p.tid = ut.tid
                AND d.pcode IN ('asset:upload', 'team:sub_admin')),
            can_delete = EXISTS (
                SELECT 1 FROM user_team_permissions p JOIN permissions d ON d.pid = p.pid
                WHERE p.uid = ut.uid AND p.tid = ut.tid
                AND d.pcode IN ('asset:delete', 'team:sub_admin'))
        """
    )
    op.drop_table("user_team_permissions")
    op.drop_table("permissions")
    op.add_column("assets", sa.Column("object_key", sa.String(255), nullable=True))
    op.execute("UPDATE assets SET path = COALESCE(file_name, '') WHERE drive_file_id IS NOT NULL")
    op.drop_column("assets", "drive_file_id")
    op.drop_column("users", "google_refresh_token")


def downgrade() -> None:
    raise RuntimeError("This migration discards Drive links and credentials and cannot be reversed")
