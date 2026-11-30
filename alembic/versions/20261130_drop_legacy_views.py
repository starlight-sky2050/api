"""Remove legacy database views.

Revision ID: 20261130_drop_views
Revises: 20261129_rustfs
"""

from alembic import op

revision = "20261130_drop_views"
down_revision = "20261129_rustfs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP VIEW IF EXISTS public.v_team_members CASCADE")
    op.execute("DROP VIEW IF EXISTS public.v_team_assets CASCADE")
    op.execute("DROP VIEW IF EXISTS public.v_user_assets CASCADE")


def downgrade() -> None:
    raise RuntimeError("Removed database views cannot be restored by this migration")
