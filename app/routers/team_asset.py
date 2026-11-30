from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import ASSET_DELETE, ASSET_UPLOAD, check_team_permission
from app.core.security import get_current_user
from app.repositories.asset import AssetRepository
from app.repositories.member import UserProfile
from app.repositories.team import TeamRepository
from app.repositories.team_asset import TeamAssetRepository
from app.schemas.team_asset import TeamAssetResponse

router = APIRouter(prefix="/api/team-assets", tags=["team-assets"])
team_router = APIRouter(prefix="/api/teams", tags=["team-assets"])


@router.get("/{tid}", response_model=list[TeamAssetResponse])
def get_team_assets(
    tid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamAssetResponse]:
    if TeamRepository(session).get_by_id(tid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found",
        )
    if not check_team_permission(session, current_user["id"], tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    return TeamAssetRepository(session).get_team_assets(tid)


@router.post(
    "/{tid}/{aid}",
    response_model=TeamAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_asset_to_team(
    tid: int,
    aid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> TeamAssetResponse:
    if TeamRepository(session).get_by_id(tid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found",
        )
    asset = AssetRepository(session).get_by_id(aid)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )
    if asset.owner_id != current_user["id"] or not check_team_permission(session, current_user["id"], tid, ASSET_UPLOAD):
        raise HTTPException(status_code=403, detail="Only an asset owner with upload permission can share this asset")

    try:
        return TeamAssetRepository(session).add_asset_to_team(tid, aid)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Asset is already shared with this team",
        ) from exc


@router.delete(
    "/{tid}/{aid}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
@team_router.delete(
    "/{tid}/assets/{aid}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_asset_from_team(
    tid: int,
    aid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Response:
    asset = AssetRepository(session).get_by_id(aid)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not check_team_permission(session, current_user["id"], tid, ASSET_DELETE):
        raise HTTPException(status_code=403, detail="Permission denied")
    if not TeamAssetRepository(session).remove_asset_from_team(tid, aid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team asset association not found",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
