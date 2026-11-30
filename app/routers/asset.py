import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.repositories.asset import AssetRepository
from app.repositories.member import UserProfile
from app.repositories.user import UserRepository
from app.schemas.asset import AssetResponse, AssetUpdate
from app.services.mesh_analyzer import analyze_asset, resolution_is_pot
from app.services.storage import delete_file_from_s3, generate_presigned_download_url, upload_file_to_s3

router = APIRouter(prefix="/api/assets", tags=["assets"])
logger = logging.getLogger(__name__)


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    file: UploadFile = File(...),
    asset_name: str = Form(..., min_length=1, max_length=100),
    description: str | None = Form(None, max_length=500),
    poly_count: int = Form(0, ge=0),
    tri_count: int = Form(0, ge=0),
    vert_count: int = Form(0, ge=0),
    texture_resolution: str | None = Form(None, max_length=50),
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Asset:
    if not asset_name.strip() or not file.filename or len(file.filename) > 255:
        raise HTTPException(status_code=422, detail="資產名稱及有效的檔案名稱為必填。")
    if "/" in file.filename or "\\" in file.filename or any(ord(char) < 32 or ord(char) == 127 for char in file.filename):
        raise HTTPException(status_code=422, detail="無效的檔案名稱。")
    user = UserRepository(session).get_by_id(current_user["id"])
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    file_bytes = file.file.read()
    analysis = analyze_asset(file_bytes, file.filename)
    texture_resolution = (texture_resolution or "").strip() or None
    if texture_resolution == "0":
        texture_resolution = None
    is_pot = resolution_is_pot(texture_resolution) if texture_resolution else analysis["is_pot"]
    object_key = f"users/{user.id}/{uuid4().hex}_{file.filename}"
    if len(object_key) > 255:
        raise HTTPException(status_code=422, detail="檔案名稱過長。")
    upload_file_to_s3(file_bytes, object_key, file.content_type or "application/octet-stream")
    asset = Asset(
        asset_name=asset_name.strip(),
        description=description,
        path=object_key,
        object_key=object_key,
        file_name=file.filename,
        file_size_bytes=len(file_bytes),
        poly_count=poly_count or analysis["poly_count"],
        tri_count=tri_count or analysis["tri_count"],
        vert_count=vert_count or analysis["vert_count"],
        texture_resolution=texture_resolution or analysis["texture_resolution"],
        is_pot=is_pot,
        owner_id=user.id,
    )
    try:
        session.add(asset)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        try:
            delete_file_from_s3(object_key)
        except Exception:
            logger.exception("Could not clean up object %s after database failure", object_key)
        raise
    session.refresh(asset)
    return asset


@router.get("", response_model=list[AssetResponse])
def get_assets(session: Session = Depends(get_db_session)) -> list[AssetResponse]:
    return AssetRepository(session).get_all()


@router.get("/{aid}", response_model=AssetResponse)
def get_asset(aid: int, session: Session = Depends(get_db_session)) -> AssetResponse:
    asset = AssetRepository(session).get_by_id(aid)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.patch("/{aid}", response_model=AssetResponse)
def update_asset(
    aid: int,
    asset: AssetUpdate,
    session: Session = Depends(get_db_session),
) -> AssetResponse:
    updated_asset = AssetRepository(session).update(
        aid, asset.model_dump(exclude_unset=True)
    )
    if updated_asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return updated_asset


@router.get("/{aid}/download")
def download_asset(
    aid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> dict[str, str]:
    repository = AssetRepository(session)
    asset = repository.get_by_id(aid)
    if asset is None or not asset.object_key:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.owner_id != current_user["id"] and not repository.can_team_member_download(aid, current_user["id"]):
        raise HTTPException(status_code=403, detail="無權限下載此資產。")
    return {"download_url": generate_presigned_download_url(asset.object_key, asset.file_name or "asset")}


@router.delete("/{aid}")
def delete_asset(
    aid: int,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> dict[str, str]:
    repository = AssetRepository(session)
    asset = repository.get_by_id(aid)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )
    if asset.owner_id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied. Only owner can delete this asset.",
        )
    if asset.object_key:
        delete_file_from_s3(asset.object_key)
    if repository.delete(aid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )
    return {"detail": "Asset deleted successfully"}
