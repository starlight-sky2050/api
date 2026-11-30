from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.permissions import TEAM_SUB_ADMIN, check_team_permission


class TeamMemberRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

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
