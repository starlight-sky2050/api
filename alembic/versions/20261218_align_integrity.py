"""Align existing database constraints and timestamps with the models."""

from alembic import op
import sqlalchemy as sa

revision = "20261218_align_integrity"
down_revision = "20261215_team_views"
branch_labels = None
depends_on = None

TIME_COLUMNS = (
    ("member", "created_at"),
    ("member", "updated_at"),
    ("asset_tags", "created_at"),
    ("user_team", "joined_at"),
)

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
LEFT JOIN public.users AS u ON u.id = a.owner_id
JOIN public.teams AS t ON t.tid = ta.tid
"""

ORIGINAL_TEAM_ASSET_DETAILS_SQL = TEAM_ASSET_DETAILS_SQL.replace(
    "LEFT JOIN public.users", "JOIN public.users"
)


def upgrade() -> None:
    for table, column in TIME_COLUMNS:
        op.alter_column(
            table, column, schema="public",
            existing_type=sa.DateTime(timezone=False),
            type_=sa.DateTime(timezone=True),
            postgresql_using=f"{column} AT TIME ZONE 'Asia/Taipei'",
        )
    for table, column in (
        ("member", "user_id"),
        ("member", "email_verified"),
        ("member", "created_at"),
        ("member", "updated_at"),
        ("asset_tags", "created_at"),
    ):
        op.alter_column(table, column, schema="public", nullable=False)
    op.create_unique_constraint("uq_member_user_id", "member", ["user_id"], schema="public")
    op.drop_constraint("users_username_key", "users", schema="public", type_="unique")
    op.execute(TEAM_ASSET_DETAILS_SQL)


def downgrade() -> None:
    op.execute(ORIGINAL_TEAM_ASSET_DETAILS_SQL)
    op.create_unique_constraint("users_username_key", "users", ["display_name"], schema="public")
    op.drop_constraint("uq_member_user_id", "member", schema="public", type_="unique")
    for table, column in (
        ("member", "user_id"),
        ("member", "email_verified"),
        ("member", "created_at"),
        ("member", "updated_at"),
        ("asset_tags", "created_at"),
    ):
        op.alter_column(table, column, schema="public", nullable=True)
    for table, column in TIME_COLUMNS:
        op.alter_column(
            table, column, schema="public",
            existing_type=sa.DateTime(timezone=True),
            type_=sa.DateTime(timezone=False),
            postgresql_using=f"{column} AT TIME ZONE 'Asia/Taipei'",
        )
