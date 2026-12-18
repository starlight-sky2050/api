import logging
from io import BytesIO
from pathlib import PurePath
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db_session
from app.core.permissions import ASSET_DELETE, check_team_permission
from app.core.security import get_current_user
from app.models.asset import Asset
from app.models.tag import Tag
from app.models.user import User
from app.models.user_team import UserTeam
from app.repositories.asset import AssetRepository
from app.repositories.asset_tag import AssetTagRepository
from app.repositories.member import UserProfile
from app.repositories.team_views import query_team_asset_details
from app.repositories.user import UserRepository
from app.schemas.asset import AssetDetailResponse, AssetResponse, AssetTeam, AssetUpdate, TeamPoolAssetResponse
from app.schemas.tag import TagResponse
from app.schemas.team_asset import TeamAssetDetailResponse
from app.services.mesh_analyzer import PREVIEW_MODEL_FORMATS, analyze_asset, generate_low_poly_preview, resolution_is_pot
from app.services.avatar import avatar_url
from app.services.storage import (
    delete_file_from_s3, generate_presigned_download_url, generate_presigned_preview_url,
    generate_presigned_thumbnail_url, upload_file_to_s3,
)

router = APIRouter(prefix="/api/assets", tags=["assets"])
logger = logging.getLogger(__name__)


def read_thumbnail(thumbnail: UploadFile) -> bytes:
    data = thumbnail.file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="縮圖不得超過 5 MB。")
    try:
        with Image.open(BytesIO(data)) as image:
            if image.format != "PNG" or max(image.size) > 4096:
                raise ValueError("Invalid thumbnail format or dimensions")
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=422, detail="縮圖必須是有效的 PNG 圖片，尺寸不超過 4096 像素。") from exc
    return data


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    file: UploadFile = File(...),
    asset_name: str = Form(..., min_length=1, max_length=100),
    description: str | None = Form(None, max_length=500),
    poly_count: int = Form(0, ge=0),
    tri_count: int = Form(0, ge=0),
    vert_count: int = Form(0, ge=0),
    texture_resolution: str | None = Form(None, max_length=50),
    thumbnail: UploadFile | None = File(None),
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> Asset:
    if not asset_name.strip() or not file.filename or len(file.filename) > 255:
        raise HTTPException(status_code=422, detail="資產名稱及有效的檔案名稱為必填。")
    if "/" in file.filename or "\\" in file.filename or any(ord(char) < 32 or ord(char) == 127 for char in file.filename):
        raise HTTPException(status_code=422, detail="無效的檔案名稱。")
    extension = PurePath(file.filename).suffix.lower()
    if extension == ".gltf":
        raise HTTPException(status_code=422, detail="不支援單檔 .gltf，請改用 .glb。")
    if extension not in PREVIEW_MODEL_FORMATS:
        raise HTTPException(status_code=422, detail="僅支援 .glb、.obj、.stl、.ply。")
    user = UserRepository(session).get_by_id(current_user["id"])
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    file_bytes = file.file.read()
    thumbnail_bytes = read_thumbnail(thumbnail) if thumbnail is not None else None
    analysis = analyze_asset(file_bytes, file.filename)
    texture_resolution = (texture_resolution or "").strip() or None
    if texture_resolution == "0":
        texture_resolution = None
    is_pot = resolution_is_pot(texture_resolution) if texture_resolution else analysis["is_pot"]
    unique_id = uuid4().hex
    object_key = f"users/{user.id}/{unique_id}_{file.filename}"
    if len(object_key) > 255:
        raise HTTPException(status_code=422, detail="檔案名稱過長。")
    preview_bytes = generate_low_poly_preview(file_bytes, file.filename)
    preview_key = f"users/{user.id}/preview/{unique_id}_low.glb" if preview_bytes is not None else None
    thumbnail_key = f"users/{user.id}/thumb/{unique_id}.png" if thumbnail_bytes is not None else None
    asset = Asset(
        asset_name=asset_name.strip(),
        description=description,
        path=object_key,
        object_key=object_key,
        preview_object_key=preview_key,
        thumbnail_object_key=thumbnail_key,
        file_name=file.filename,
        file_size_bytes=len(file_bytes),
        poly_count=poly_count or analysis["poly_count"],
        tri_count=tri_count or analysis["tri_count"],
        vert_count=vert_count or analysis["vert_count"],
        texture_resolution=texture_resolution or analysis["texture_resolution"],
        is_pot=is_pot,
        owner_id=user.id,
    )
    uploaded_keys: list[str] = []
    try:
        uploaded_keys.append(object_key)
        upload_file_to_s3(file_bytes, object_key, file.content_type or "application/octet-stream")
        if preview_key is not None and preview_bytes is not None:
            uploaded_keys.append(preview_key)
            upload_file_to_s3(preview_bytes, preview_key, "model/gltf-binary")
        if thumbnail_key is not None and thumbnail_bytes is not None:
            uploaded_keys.append(thumbnail_key)
            upload_file_to_s3(thumbnail_bytes, thumbnail_key, "image/png")
        session.add(asset)
        session.commit()
    except Exception:
        session.rollback()
        for key in reversed(uploaded_keys):
            try:
                delete_file_from_s3(key)
            except Exception:
                logger.exception("Could not clean up object %s after upload failure", key)
        raise
    session.refresh(asset)
    return asset


@router.get("", response_model=list[AssetResponse])
def get_assets(
    response: Response,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[AssetResponse]:
    assets = AssetRepository(session).get_visible(current_user["id"])
    tags = AssetTagRepository(session).get_tags_by_assets([asset.aid for asset in assets])
    owners = owner_avatars(session, assets)
    response.headers["Cache-Control"] = "private, no-store"
    return [
        asset_with_tags(asset, tags, owners.get(asset.owner_id) if asset.owner_id is not None else None)
        for asset in assets
    ]


def owner_avatars(session: Session, assets: list[Asset]) -> dict[int, str | None]:
    ids = {asset.owner_id for asset in assets if asset.owner_id is not None}
    users = session.scalars(select(User).where(User.id.in_(ids)))
    return {user.id: avatar_url(user.avatar_object_key, user.avatar_url) for user in users}


def asset_with_tags(asset: Asset, tags: dict[int, list[Tag]], owner_avatar_url: str | None = None) -> AssetResponse:
    result = AssetResponse.model_validate(asset)
    result.owner_avatar_url = owner_avatar_url
    result.tags = [TagResponse.model_validate(tag) for tag in tags.get(asset.aid, [])]
    if asset.thumbnail_object_key:
        result.thumbnail_url = generate_presigned_thumbnail_url(asset.thumbnail_object_key)
    return result


@router.get("/team-pool", response_model=list[TeamPoolAssetResponse] | list[TeamAssetDetailResponse])
def get_team_pool(
    response: Response,
    tid: int | None = Query(None),
    q: str | None = None,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> list[TeamPoolAssetResponse] | list[TeamAssetDetailResponse]:
    uid = current_user["id"]
    query = (q or "").strip().casefold()
    if tid is not None:
        if not check_team_permission(session, uid, tid):
            raise HTTPException(status_code=403, detail="Permission denied")
        rows = query_team_asset_details(session, tid=tid)
        downloadable_ids = AssetRepository(session).get_team_downloadable_ids(
            [row["aid"] for row in rows], uid,
        )
        can_remove = check_team_permission(session, uid, tid, ASSET_DELETE)
        response.headers["Cache-Control"] = "private, no-store"
        return [
            TeamAssetDetailResponse.model_validate({
                **row,
                "can_download": row["owner_id"] == uid or row["aid"] in downloadable_ids,
                "can_edit": row["owner_id"] == uid,
                "can_remove": can_remove,
            })
            for row in rows
            if not query or any(query in value.casefold() for value in [
                row["asset_name"], row["owner_name"] or "", row["team_name"],
            ])
        ]
    grouped: dict[int, TeamPoolAssetResponse] = {}
    members = {
        member.tid: member
        for member in session.scalars(select(UserTeam).where(UserTeam.uid == current_user["id"]))
    }
    rows = query_team_asset_details(
        session, tids=list(members), exclude_owner_id=current_user["id"],
    )
    response.headers["Cache-Control"] = "private, no-store"
    for row in rows:
        member = members[row["tid"]]
        if row["aid"] not in grouped:
            grouped[row["aid"]] = TeamPoolAssetResponse.model_validate({
                **row, "teams": [], "can_download": False,
            })
        item = grouped[row["aid"]]
        item.teams.append(AssetTeam(tid=row["tid"], name=row["team_name"]))
        item.can_download = item.can_download or member.is_owner or member.is_sub_admin or member.can_download
    return [
        item for item in grouped.values()
        if not query or any(query in value.casefold() for value in [
            item.asset_name, item.owner_name or "", *(team.name for team in item.teams)
        ])
    ]


@router.get("/{aid}", response_model=AssetDetailResponse)
def get_asset(
    aid: int,
    response: Response,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> AssetDetailResponse:
    repository = AssetRepository(session)
    asset = repository.get_by_id(aid)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    can_download = asset.owner_id == current_user["id"] or repository.can_team_member_download(aid, current_user["id"])
    if not can_download and not repository.is_shared_with_member(aid, current_user["id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="無權限檢視此資產。")
    preview_url = None
    if can_download and asset.object_key and PurePath(asset.file_name or "").suffix.lower() in PREVIEW_MODEL_FORMATS:
        preview_url = generate_presigned_preview_url(asset.object_key)
    elif not can_download and asset.preview_object_key:
        preview_url = generate_presigned_preview_url(asset.preview_object_key, expires_in=60)
    response.headers["Cache-Control"] = "private, no-store"
    return AssetDetailResponse(
        **asset_with_tags(asset, AssetTagRepository(session).get_tags_by_assets([aid]),
                          owner_avatars(session, [asset]).get(asset.owner_id)
                          if asset.owner_id is not None else None).model_dump(),
        preview_url=preview_url,
        is_low_poly_preview=not can_download,
        can_download=can_download,
    )


@router.patch("/{aid}", response_model=AssetResponse)
def update_asset(
    aid: int,
    asset: AssetUpdate,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> AssetResponse:
    repository = AssetRepository(session)
    existing_asset = repository.get_by_id(aid)
    if existing_asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    if existing_asset.owner_id != current_user["id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can update this asset")
    changes = asset.model_dump(exclude_unset=True)
    if "asset_name" in changes and changes["asset_name"] is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="資產名稱不可為空。")
    updated_asset = repository.update(aid, changes)
    if updated_asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return updated_asset


@router.get("/{aid}/download")
def download_asset(
    aid: int,
    response: Response,
    session: Session = Depends(get_db_session),
    current_user: UserProfile = Depends(get_current_user),
) -> dict[str, str]:
    repository = AssetRepository(session)
    asset = repository.get_by_id(aid)
    if asset is None or not asset.object_key:
        raise HTTPException(status_code=404, detail="Asset not found")
    if asset.owner_id != current_user["id"] and not repository.can_team_member_download(aid, current_user["id"]):
        raise HTTPException(status_code=403, detail="無權限下載此資產。")
    response.headers["Cache-Control"] = "private, no-store"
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
    if asset.preview_object_key:
        delete_file_from_s3(asset.preview_object_key)
    if asset.thumbnail_object_key:
        delete_file_from_s3(asset.thumbnail_object_key)
    if asset.object_key:
        delete_file_from_s3(asset.object_key)
    if repository.delete(aid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )
    return {"detail": "Asset deleted successfully"}
