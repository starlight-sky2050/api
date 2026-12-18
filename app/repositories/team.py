import secrets
from typing import Any

from sqlalchemy import Column, Integer, MetaData, Table, select, text
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.models.team import Team
from app.models.user_team import UserTeam


team_summary = Table(
    "v_team_summary",
    MetaData(),
    Column("tid", Team.tid.type),
    Column("team_name", Team.team_name.type),
    Column("description", Team.description.type),
    Column("avatar_object_key", Team.avatar_object_key.type),
    Column("invite_code", Team.invite_code.type),
    Column("created_at", Team.created_at.type),
    Column("member_count", Integer),
    schema="public",
)


class TeamRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_my_teams(self, user_id: int) -> list[tuple[RowMapping, UserTeam]]:
        statement = (
            select(team_summary, UserTeam)
            .join(UserTeam, UserTeam.tid == team_summary.c.tid)
            .where(UserTeam.uid == user_id)
            .order_by(team_summary.c.tid)
        )
        return [(row, row[UserTeam]) for row in self.session.execute(statement).mappings()]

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

    def create(self, team_data: dict[str, Any], owner_id: int, *, commit: bool = True) -> Team:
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
            if commit:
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