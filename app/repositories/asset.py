from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.team_asset import TeamAsset
from app.models.user_team import UserTeam
from app.core.permissions import ASSET_DOWNLOAD, check_team_permission


class AssetRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all(self) -> list[Asset]:
        return list(self.session.scalars(select(Asset).order_by(Asset.aid)).all())

    def get_visible(self, user_id: int) -> list[Asset]:
        shared = select(TeamAsset.aid).join(UserTeam, UserTeam.tid == TeamAsset.tid).where(UserTeam.uid == user_id)
        statement = select(Asset).where(or_(Asset.owner_id == user_id, Asset.aid.in_(shared))).order_by(Asset.aid)
        return list(self.session.scalars(statement))

    def get_by_id(self, aid: int) -> Asset | None:
        return self.session.get(Asset, aid)

    def can_team_member_download(self, aid: int, user_id: int) -> bool:
        return aid in self.get_team_downloadable_ids([aid], user_id)

    def get_team_downloadable_ids(self, aids: list[int], user_id: int) -> set[int]:
        if not aids:
            return set()
        rows = self.session.execute(
            select(TeamAsset.aid, UserTeam)
            .join(UserTeam, UserTeam.tid == TeamAsset.tid)
            .where(TeamAsset.aid.in_(aids), UserTeam.uid == user_id)
        ).all()
        return {
            aid for aid, member in rows
            if check_team_permission(self.session, user_id, member.tid, ASSET_DOWNLOAD)
        }

    def is_shared_with_member(self, aid: int, user_id: int) -> bool:
        statement = (
            select(TeamAsset.aid)
            .join(UserTeam, UserTeam.tid == TeamAsset.tid)
            .where(TeamAsset.aid == aid, UserTeam.uid == user_id)
        )
        return bool(self.session.scalar(select(statement.exists())))

    def can_edit_tags(self, asset: Asset, user_id: int) -> bool:
        if asset.owner_id == user_id:
            return True
        statement = (
            select(TeamAsset.aid)
            .join(UserTeam, UserTeam.tid == TeamAsset.tid)
            .where(TeamAsset.aid == asset.aid, UserTeam.uid == user_id,
                   or_(UserTeam.is_owner.is_(True), UserTeam.is_sub_admin.is_(True)))
        )
        return bool(self.session.scalar(select(statement.exists())))

    def create(self, asset_data: dict[str, Any], owner_id: int) -> Asset:
        asset = Asset(**asset_data, owner_id=owner_id)
        self.session.add(asset)
        self.session.commit()
        self.session.refresh(asset)
        return asset

    def create_asset(self, asset_data: dict[str, Any], owner_id: int) -> Asset:
        return self.create(asset_data, owner_id)

    def update(self, aid: int, asset_data: dict[str, Any]) -> Asset | None:
        asset = self.get_by_id(aid)
        if asset is None:
            return None

        for field, value in asset_data.items():
            setattr(asset, field, value)
        self.session.commit()
        self.session.refresh(asset)
        return asset

    def delete(self, aid: int) -> Asset | None:
        asset = self.get_by_id(aid)
        if asset is None:
            return None

        self.session.delete(asset)
        self.session.commit()
        return asset