from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.asset import AssetResponse


class TeamAssetCreate(BaseModel):
    aid: int


class TeamAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tid: int
    aid: int
    shared_at: datetime


class TeamAssetDetailResponse(AssetResponse):
    tid: int
    team_name: str
    asset_created_at: datetime
    shared_at: datetime
    owner_name: str | None
    can_download: bool
    can_edit: bool
    can_remove: bool
