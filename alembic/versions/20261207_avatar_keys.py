"""Add private object keys for user and team avatars."""

from alembic import op
import sqlalchemy as sa

revision = "20261207_avatar"
down_revision = "20261205_thumbnail"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("avatar_object_key", sa.String(255), nullable=True))
    op.add_column("teams", sa.Column("avatar_object_key", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("teams", "avatar_object_key")
    op.drop_column("users", "avatar_object_key")
