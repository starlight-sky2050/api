from pydantic import BaseModel, ConfigDict, Field, field_validator


class JoinTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invite_code: str = Field(min_length=8, max_length=8, pattern=r"^[0-9A-F]{8}$")

    @field_validator("invite_code", mode="before")
    @classmethod
    def normalize_invite_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class TeamPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    can_download: bool
    can_upload: bool
    can_delete: bool
    is_sub_admin: bool
