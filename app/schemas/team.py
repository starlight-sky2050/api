from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TeamBase(BaseModel):
    team_name: str = Field(max_length=100)
    description: str | None = Field(default=None, max_length=500)


class TeamCreate(TeamBase):
    model_config = ConfigDict(extra="forbid")

    @field_validator("team_name")
    @classmethod
    def validate_team_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Team name must not be empty")
        return value


class TeamUpdate(BaseModel):
    team_name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class TeamResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tid: int
    team_name: str
    description: str | None
    invite_code: str | None
    created_at: datetime
    member_count: int | None = None
    can_upload: bool = False
    is_owner: bool = False
    is_sub_admin: bool = False
    avatar_url: str | None = None