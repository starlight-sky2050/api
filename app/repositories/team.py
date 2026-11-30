import secrets
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.team import Team
from app.models.user_team import UserTeam


class TeamRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_my_teams(self, user_id: int) -> list[tuple[Team, int]]:
        counts = (
            select(UserTeam.tid, func.count(UserTeam.uid).label("member_count"))
            .group_by(UserTeam.tid)
            .subquery()
        )
        statement = (
            select(Team, counts.c.member_count)
            .join(UserTeam, UserTeam.tid == Team.tid)
            .join(counts, counts.c.tid == Team.tid)
            .where(UserTeam.uid == user_id)
            .order_by(Team.tid)
        )
        return [(team, count) for team, count in self.session.execute(statement)]

    def get_by_id(self, tid: int) -> Team | None:
        return self.session.get(Team, tid)

    def get_by_invite_code(self, invite_code: str) -> Team | None:
        return self.session.scalar(select(Team).where(Team.invite_code == invite_code))

    def is_member(self, tid: int, user_id: int) -> bool:
        return bool(
            self.session.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM user_team
                        WHERE tid = :tid AND uid = :user_id
                    )
                    """
                ),
                {"tid": tid, "user_id": user_id},
            ).scalar_one()
        )

    def add_member(self, tid: int, user_id: int) -> None:
        self.session.execute(
            text(
                """
                INSERT INTO user_team (tid, uid, is_owner)
                VALUES (:tid, :user_id, FALSE)
                """
            ),
            {"tid": tid, "user_id": user_id},
        )
        self.session.commit()

    def create(self, team_data: dict[str, Any], owner_id: int) -> Team:
        team_data = dict(team_data)
        invite_code = self._generate_invite_code()
        while self.get_by_invite_code(invite_code) is not None:
            invite_code = self._generate_invite_code()
        team_data["invite_code"] = invite_code

        team = Team(**team_data)
        try:
            self.session.add(team)
            self.session.flush()
            self.session.execute(
                text(
                    """
                    INSERT INTO user_team (uid, tid, is_owner)
                    VALUES (:uid, :tid, TRUE)
                    """
                ),
                {"uid": owner_id, "tid": team.tid},
            )
            self.session.commit()
            self.session.refresh(team)
            return team
        except Exception:
            self.session.rollback()
            raise

    def update(self, tid: int, team_data: dict[str, Any]) -> Team | None:
        team = self.get_by_id(tid)
        if team is None:
            return None

        for field, value in team_data.items():
            setattr(team, field, value)
        self.session.commit()
        self.session.refresh(team)
        return team

    def delete(self, tid: int) -> Team | None:
        team = self.get_by_id(tid)
        if team is None:
            return None

        self.session.delete(team)
        self.session.commit()
        return team

    @staticmethod
    def _generate_invite_code() -> str:
        return secrets.token_hex(4).upper()