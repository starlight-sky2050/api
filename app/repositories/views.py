from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.team import Team
from app.models.team_asset import TeamAsset
from app.models.user import User
from app.models.user_team import UserTeam


class ViewRepository:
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

    def get_user_assets(self, uid: int) -> list[dict[str, Any]]:
        statement = (
            select(Asset, User.display_name.label("owner_name"))
            .join(User, User.id == Asset.owner_id)
            .where(Asset.owner_id == uid)
            .order_by(Asset.created_at.desc(), Asset.aid.desc())
        )
        return [
            {"asset": asset, "owner_name": owner_name}
            for asset, owner_name in self.session.execute(statement)
        ]

    def get_team_assets(self, tid: int) -> list[dict[str, Any]]:
        statement = (
            select(TeamAsset, Team.team_name, Asset, User.display_name.label("owner_name"))
            .join(Team, Team.tid == TeamAsset.tid)
            .join(Asset, Asset.aid == TeamAsset.aid)
            .join(User, User.id == Asset.owner_id)
            .where(TeamAsset.tid == tid)
            .order_by(TeamAsset.aid)
        )
        return [
            {
                "tid": association.tid,
                "team_name": team_name,
                "asset": asset,
                "asset_created_at": asset.created_at,
                "shared_at": association.shared_at,
                "owner_name": owner_name,
            }
            for association, team_name, asset, owner_name in self.session.execute(statement)
        ]
