from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.repositories.user import UserRepository
from app.repositories.member import UserProfile
from app.schemas.user import (
    UserCreate,
    UserProfileResponse,
    UserProfileUpdate,
    UserResponse,
    UserUpdate,
)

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
    current_user: UserProfile = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> UserProfileResponse:
    profile = UserRepository(session).get_profile_data(current_user["id"])
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserProfileResponse(**profile)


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
    return UserProfileResponse(**profile)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user: UserCreate,
    session: Session = Depends(get_db_session),
) -> UserResponse:
    return UserRepository(session).create(user.model_dump())


@router.get("", response_model=list[UserResponse])
def get_users(session: Session = Depends(get_db_session)) -> list[UserResponse]:
    return UserRepository(session).get_all()


@router.get("/{uid}", response_model=UserResponse)
def get_user(uid: int, session: Session = Depends(get_db_session)) -> UserResponse:
    user = UserRepository(session).get_by_id(uid)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.patch("/{uid}", response_model=UserResponse)
def update_user(
    uid: int,
    user: UserUpdate,
    session: Session = Depends(get_db_session),
) -> UserResponse:
    updated_user = UserRepository(session).update(
        uid, user.model_dump(exclude_unset=True)
    )
    if updated_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return updated_user


@router.delete("/{uid}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_user(uid: int, session: Session = Depends(get_db_session)) -> Response:
    deleted_user = UserRepository(session).delete(uid)
    if deleted_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)