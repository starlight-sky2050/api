from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.permissions import TEAM_SUB_ADMIN, check_team_permission
from app.models.team import Team
from app.models.user import User
from app.models.user_team import UserTeam


class TeamMemberRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_team_members(self, tid: int) -> list[dict[str, Any]]:
        statement = (
            select(
                UserTeam.tid,
                Team.team_name,
                UserTeam.uid,
                User.display_name.label("username"),
                User.display_name,
                User.email,
                User.avatar_url,
                User.avatar_object_key,
                UserTeam.is_owner,
                UserTeam.joined_at,
                UserTeam.is_sub_admin,
                UserTeam.can_download,
                UserTeam.can_upload,
                UserTeam.can_delete,
            )
            .join(User, User.id == UserTeam.uid)
            .join(Team, Team.tid == UserTeam.tid)
            .where(UserTeam.tid == tid)
            .order_by(UserTeam.uid)
        )
        return [dict(row) for row in self.session.execute(statement).mappings()]

    def get_member_is_owner(self, tid: int, uid: int) -> bool | None:
        result = self.session.execute(
            text(
                "SELECT is_owner FROM user_team "
                "WHERE tid = :tid AND uid = :uid"
            ),
            {"tid": tid, "uid": uid},
        ).scalar_one_or_none()
        return None if result is None else bool(result)

    def has_admin_permission(self, tid: int, uid: int) -> bool:
        return check_team_permission(self.session, uid, tid, TEAM_SUB_ADMIN)

    def can_manage(self, tid: int, uid: int) -> bool:
        is_owner = self.get_member_is_owner(tid, uid)
        return is_owner is not None and (is_owner or self.has_admin_permission(tid, uid))

    def remove_member(self, tid: int, uid: int) -> bool:
        result = self.session.execute(
            text("DELETE FROM user_team WHERE tid = :tid AND uid = :uid"),
            {"tid": tid, "uid": uid},
        )
        self.session.commit()
        return result.rowcount > 0
