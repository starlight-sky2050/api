from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset_tag import AssetTag
from app.models.tag import Tag
from app.models.user_tag import UserTag
from app.repositories.member import UserProfile
from app.repositories.tag import TagRepository
from app.routers.asset_tag import require_tag_editor
from app.schemas.tag import AvailableCustomTag, AvailableTags, CustomTagCreate, TagResponse

router = APIRouter(prefix="/api/tags", tags=["tags"])


@router.get("", response_model=AvailableTags)
def get_tags(
    scope: Literal["personal", "team"] = "personal",
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> AvailableTags:
    repository = TagRepository(session)
    system, custom = repository.get_available(current_user["id"], scope == "team")
    owned_ids = repository.get_owned_ids(current_user["id"])
    return AvailableTags(
        system_tags=[TagResponse.model_validate(tag) for tag in system],
        custom_tags=[AvailableCustomTag(**TagResponse.model_validate(tag).model_dump(), is_personal=tag.tgid in owned_ids) for tag in custom],
    )


@router.post("/custom", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
def create_custom_tag(
    request: CustomTagCreate,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TagResponse:
    name = request.tag_name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="標籤名稱不可為空。")
    if request.aid is not None:
        require_tag_editor(session, request.aid, current_user["id"])
    repository = TagRepository(session)
    tag = repository.find_or_create(name, "custom")
    if tag.tag_type == "custom":
        repository.add_association(UserTag, uid=current_user["id"], tgid=tag.tgid)
    if request.aid is not None:
        repository.add_association(AssetTag, aid=request.aid, tgid=tag.tgid)
    session.commit()
    return TagResponse.model_validate(tag)


@router.delete("/custom/{tgid}", status_code=status.HTTP_204_NO_CONTENT)
def delete_custom_tag(
    tgid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> None:
    tag = session.scalar(select(Tag).where(Tag.tgid == tgid).with_for_update())
    if tag is None:
        raise HTTPException(status_code=404, detail="找不到自訂標籤。")
    if tag.tag_type != "custom":
        raise HTTPException(status_code=403, detail="系統標籤不可刪除。")
    if session.get(UserTag, (current_user["id"], tgid)) is None:
        raise HTTPException(status_code=404, detail="找不到個人的自訂標籤。")
    TagRepository(session).remove_personal(current_user["id"], tag)
    session.commit()
