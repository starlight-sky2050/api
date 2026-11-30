from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class UserTeam(Base):
    __tablename__ = "user_team"

    uid: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tid: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("teams.tid", ondelete="CASCADE"),
        primary_key=True,
    )
    is_owner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, server_default=func.now())
    is_sub_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    can_download: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    can_upload: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    can_delete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
