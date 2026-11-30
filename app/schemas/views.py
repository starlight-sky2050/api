from datetime import datetime

from pydantic import BaseModel

from app.schemas.asset import AssetResponse


class TeamMemberViewResponse(BaseModel):
    tid: int
    team_name: str
    uid: int
    username: str | None
    display_name: str | None
    email: str | None
    avatar_url: str | None
    is_owner: bool
    joined_at: datetime | None
    is_sub_admin: bool
    can_download: bool
    can_upload: bool
    can_delete: bool


class UserAssetViewResponse(AssetResponse):
    owner_name: str | None


class TeamAssetViewResponse(AssetResponse):
    tid: int
    team_name: str
    asset_created_at: datetime
    shared_at: datetime
    owner_name: str | None