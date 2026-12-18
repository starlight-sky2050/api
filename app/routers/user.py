from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.models.user import User
from app.repositories.user import UserRepository
from app.repositories.member import UserProfile
from app.schemas.user import (
    UserProfileResponse,
    UserProfileUpdate,
)
from app.services.avatar import avatar_url, read_avatar, replace_avatar

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me/storage")
def get_my_storage(
    current_user: UserProfile = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict[str, int | float | bool | None | str]:
    user = UserRepository(session).get_by_id(current_user["id"])
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    used = session.scalar(
        select(func.coalesce(func.sum(Asset.file_size_bytes), 0)).where(
            Asset.owner_id == user.id
        )
    )
    unknown = session.scalar(
        select(func.count(Asset.aid)).where(
            Asset.owner_id == user.id,
            Asset.file_size_bytes.is_(None),
        )
    )
    used_bytes = int(used or 0)
    return {
        "source": "rustfs",
        "used_bytes": used_bytes,
        "total_bytes": 10 * 1024 ** 3,
        "used_gb": used_bytes / 1024 ** 3,
        "total_gb": 10.0,
        "unknown_file_count": int(unknown or 0),
    }


@router.get("/me", response_model=UserProfileResponse)
def get_my_profile(
    response: Response,
    current_user: UserProfile = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> UserProfileResponse:
    profile = UserRepository(session).get_profile_data(current_user["id"])
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    profile["avatar_url"] = avatar_url(profile["avatar_object_key"], profile["avatar_url"])
    response.headers["Cache-Control"] = "private, no-store"
    return UserProfileResponse(**profile)


@router.post("/me/avatar")
def update_my_avatar(
    file: UploadFile = File(...),
    current_user: UserProfile = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> dict[str, str]:
    data = read_avatar(file)
    user = session.scalar(select(User).where(User.id == current_user["id"]).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {"avatar_url": replace_avatar(session, user, f"avatars/users/{user.id}", data)}


@router.patch("/me", response_model=UserProfileResponse)
def update_my_profile(
    update: UserProfileUpdate,
    current_user: UserProfile = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> UserProfileResponse:
    repository = UserRepository(session)
    updated_user = repository.update(
        current_user["id"],
        update.model_dump(exclude_unset=True),
    )
    if updated_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    profile = repository.get_profile_data(current_user["id"])
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    profile["avatar_url"] = avatar_url(profile["avatar_object_key"], profile["avatar_url"])
    return UserProfileResponse(**profile)