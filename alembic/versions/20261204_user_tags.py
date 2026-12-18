"""Associate custom tags with users.

Revision ID: 20261204_user_tags
Revises: 20261130_preview
"""

from alembic import op
import sqlalchemy as sa

revision = "20261204_user_tags"
down_revision = "20261130_preview"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("user_tags"):
        columns = {column["name"]: column for column in inspector.get_columns("user_tags")}
        primary_key = set(inspector.get_pk_constraint("user_tags")["constrained_columns"])
        foreign_keys = {
            (tuple(key["constrained_columns"]), key["referred_table"], tuple(key["referred_columns"]),
             key["options"].get("ondelete", "").upper())
            for key in inspector.get_foreign_keys("user_tags")
        }
        expected = {(("uid",), "users", ("id",), "CASCADE"), (("tgid",), "tags", ("tgid",), "CASCADE")}
        if (set(columns) != {"uid", "tgid", "created_at"} or primary_key != {"uid", "tgid"}
                or not expected.issubset(foreign_keys)
                or not isinstance(columns["uid"]["type"], sa.Integer)
                or not isinstance(columns["tgid"]["type"], sa.Integer)
                or not isinstance(columns["created_at"]["type"], sa.DateTime)
                or any(columns[name]["nullable"] for name in columns)
                or columns["created_at"]["default"] is None):
            raise RuntimeError("Existing user_tags table is incompatible; migration stopped without modifying it")
    else:
        op.create_table(
            "user_tags",
            sa.Column("uid", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("tgid", sa.Integer(), sa.ForeignKey("tags.tgid", ondelete="CASCADE"), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    op.execute("UPDATE tags SET tag_type = 'custom' WHERE tag_type IS NULL OR tag_type NOT IN ('system', 'custom')")
    existing_index = next((index for index in inspector.get_indexes("tags") if index["name"] == "uq_tags_lower_name"), None)
    if existing_index is not None:
        expressions = existing_index.get("expressions") or []
        if not existing_index["unique"] or len(expressions) != 1 or not expressions[0].lower().startswith("lower(tag_name"):
            raise RuntimeError("Existing uq_tags_lower_name index is incompatible")
    else:
        op.create_index("uq_tags_lower_name", "tags", [sa.text("lower(tag_name)")], unique=True, if_not_exists=True)
    op.execute(
        "INSERT INTO user_tags (uid, tgid) "
        "SELECT DISTINCT assets.owner_id, asset_tags.tgid "
        "FROM asset_tags JOIN assets ON assets.aid = asset_tags.aid "
        "JOIN tags ON tags.tgid = asset_tags.tgid WHERE tags.tag_type = 'custom' "
        "AND NOT EXISTS (SELECT 1 FROM user_tags WHERE user_tags.uid = assets.owner_id "
        "AND user_tags.tgid = asset_tags.tgid)"
    )


def downgrade() -> None:
    op.drop_index("uq_tags_lower_name", table_name="tags")
    op.drop_table("user_tags")
