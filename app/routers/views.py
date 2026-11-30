from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import check_team_permission
from app.core.security import get_current_user
from app.repositories.member import UserProfile
from app.repositories.views import ViewRepository
from app.schemas.asset import AssetResponse
from app.schemas.views import (
    TeamAssetViewResponse,
    TeamMemberViewResponse,
    UserAssetViewResponse,
)

router = APIRouter(prefix="/api/views", tags=["views"])


@router.get("/teams/{tid}/members", response_model=list[TeamMemberViewResponse])
def get_team_members(
    tid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamMemberViewResponse]:
    if not check_team_permission(session, current_user["id"], tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    return ViewRepository(session).get_team_members(tid)


@router.get("/users/{uid}/assets", response_model=list[UserAssetViewResponse])
def get_user_assets(
    uid: int,
    session: Session = Depends(get_db_session),
) -> list[UserAssetViewResponse]:
    return [
        UserAssetViewResponse.model_validate({
            **AssetResponse.model_validate(row["asset"]).model_dump(),
            "owner_name": row["owner_name"],
        })
        for row in ViewRepository(session).get_user_assets(uid)
    ]


@router.get("/teams/{tid}/assets", response_model=list[TeamAssetViewResponse])
def get_team_assets(
    tid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamAssetViewResponse]:
    if not check_team_permission(session, current_user["id"], tid):
        raise HTTPException(status_code=403, detail="Permission denied")
    return [
        TeamAssetViewResponse.model_validate({
            **AssetResponse.model_validate(row["asset"]).model_dump(),
            "tid": row["tid"],
            "team_name": row["team_name"],
            "asset_created_at": row["asset_created_at"],
            "shared_at": row["shared_at"],
            "owner_name": row["owner_name"],
        })
        for row in ViewRepository(session).get_team_assets(tid)
    ]