from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas.tag import TagResponse


class AssetCreate(BaseModel):
    asset_name: str = Field(max_length=100)
    description: str | None = Field(default=None, max_length=500)
    path: str = Field(max_length=255)
    poly_count: int = 0
    tri_count: int = 0
    vert_count: int = 0
    texture_resolution: str | None = Field(default=None, max_length=50)
    is_pot: bool = False


class AssetUpdate(BaseModel):
    asset_name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("asset_name", mode="before")
    @classmethod
    def validate_asset_name(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("資產名稱不可為空白。")
        return value


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    aid: int
    owner_id: int | None
    owner_avatar_url: str | None = None
    asset_name: str
    description: str | None
    thumbnail_url: str | None = None
    file_name: str | None
    file_size_bytes: int | None
    poly_count: int
    tri_count: int
    vert_count: int
    texture_resolution: str | None
    is_pot: bool
    created_at: datetime
    tags: list[TagResponse] = Field(default_factory=list)


class AssetDetailResponse(AssetResponse):
    preview_url: str | None
    is_low_poly_preview: bool
    can_download: bool


class AssetTeam(BaseModel):
    tid: int
    name: str


class TeamPoolAssetResponse(AssetResponse):
    owner_name: str | None
    teams: list[AssetTeam]
    can_download: bool