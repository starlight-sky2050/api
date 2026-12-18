"""Add reusable team asset and team summary views."""

from alembic import op

revision = "20261215_team_views"
down_revision = "20261207_avatar"
branch_labels = None
depends_on = None

TEAM_ASSET_DETAILS_SQL = """
CREATE OR REPLACE VIEW public.v_team_asset_details AS
SELECT ta.tid, t.team_name, ta.shared_at,
       a.aid, a.owner_id, u.display_name AS owner_name,
       u.avatar_object_key AS owner_avatar_object_key,
       u.avatar_url AS owner_avatar_fallback,
       a.asset_name, a.description, a.thumbnail_object_key,
       a.file_name, a.file_size_bytes, a.poly_count, a.tri_count,
       a.vert_count, a.texture_resolution, a.is_pot,
       a.created_at AS asset_created_at
FROM public.team_assets AS ta
JOIN public.assets AS a ON a.aid = ta.aid
JOIN public.users AS u ON u.id = a.owner_id
JOIN public.teams AS t ON t.tid = ta.tid
"""

TEAM_SUMMARY_SQL = """
CREATE OR REPLACE VIEW public.v_team_summary AS
SELECT t.tid, t.team_name, t.description, t.avatar_object_key,
       t.invite_code, t.created_at, COUNT(ut.uid) AS member_count
FROM public.teams AS t
LEFT JOIN public.user_team AS ut ON ut.tid = t.tid
GROUP BY t.tid, t.team_name, t.description, t.avatar_object_key,
         t.invite_code, t.created_at
"""


def upgrade() -> None:
    op.execute(TEAM_ASSET_DETAILS_SQL)
    op.execute(TEAM_SUMMARY_SQL)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS public.v_team_summary")
    op.execute("DROP VIEW IF EXISTS public.v_team_asset_details")
