from pydantic import BaseModel, ConfigDict, Field


class TagBase(BaseModel):
    tag_name: str = Field(max_length=100)
    tag_type: str | None = Field(default=None, max_length=50)


class TagCreate(TagBase):
    pass


class TagUpdate(BaseModel):
    tag_name: str | None = Field(default=None, max_length=100)
    tag_type: str | None = Field(default=None, max_length=50)


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tgid: int
    tag_name: str
    tag_type: str | None


class CustomTagCreate(BaseModel):
    tag_name: str = Field(min_length=1, max_length=100)
    aid: int | None = Field(default=None, gt=0)


class AvailableCustomTag(TagResponse):
    is_personal: bool


class AvailableTags(BaseModel):
    system_tags: list[TagResponse]
    custom_tags: list[AvailableCustomTag]