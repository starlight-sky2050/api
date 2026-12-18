from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.repositories.asset import AssetRepository
from app.repositories.asset_tag import AssetTagRepository
from app.repositories.member import UserProfile
from app.repositories.tag import TagRepository
from app.schemas.asset_tag import AssetTagResponse

router = APIRouter(prefix="/api/asset-tags", tags=["asset-tags"])


def require_tag_editor(session: Session, aid: int, uid: int) -> Asset:
    repository = AssetRepository(session)
    asset = repository.get_by_id(aid)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not repository.can_edit_tags(asset, uid):
        raise HTTPException(status_code=403, detail="無權修改此資產的標籤。")
    return asset


@router.post(
    "/{aid}/{tgid}",
    response_model=AssetTagResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_tag_to_asset(
    aid: int,
    tgid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> AssetTagResponse:
    require_tag_editor(session, aid, current_user["id"])
    if TagRepository(session).get_by_id(tgid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    try:
        AssetTagRepository(session).add_tag_to_asset(aid, tgid)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tag is already assigned to this asset",
        ) from exc

    tag = TagRepository(session).get_by_id(tgid)
    if tag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )
    return AssetTagResponse(
        aid=aid,
        tgid=tag.tgid,
        tag_name=tag.tag_name,
        tag_type=tag.tag_type,
    )


@router.delete(
    "/{aid}/{tgid}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_tag_from_asset(
    aid: int,
    tgid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Response:
    require_tag_editor(session, aid, current_user["id"])
    if not AssetTagRepository(session).remove_tag_from_asset(aid, tgid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset tag association not found",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
