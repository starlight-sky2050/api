import logging
from pathlib import PurePath
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.models.team import Team
from app.models.user import User
from app.services.storage import (
    delete_file_from_s3, generate_presigned_preview_url, process_avatar_image, upload_file_to_s3,
)

logger = logging.getLogger(__name__)


def avatar_url(key: str | None, fallback: str | None = None) -> str | None:
    return generate_presigned_preview_url(key, expires_in=3600) if key else fallback


def read_avatar(file: UploadFile) -> bytes:
    if not file.filename or PurePath(file.filename).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=422, detail="頭像僅支援 JPG、PNG 或 WebP 圖片。")
    data = file.file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="頭像不得超過 5 MB。")
    try:
        return process_avatar_image(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="頭像圖片無效或尺寸過大。") from exc


def replace_avatar(session: Session, owner: User | Team, prefix: str, data: bytes) -> str:
    old_key = owner.avatar_object_key
    key = f"{prefix}/{uuid4().hex}.webp"
    try:
        upload_file_to_s3(data, key, "image/webp")
        url = generate_presigned_preview_url(key, expires_in=3600)
        owner.avatar_object_key = key
        session.commit()
    except Exception:
        session.rollback()
        try:
            delete_file_from_s3(key)
        except Exception:
            logger.exception("Could not clean up new avatar object %s", key)
        raise
    if old_key:
        try:
            delete_file_from_s3(old_key)
        except Exception as exc:
            logger.exception("Could not delete old avatar object %s", old_key)
            raise HTTPException(status_code=500, detail="新頭像已儲存，但舊頭像清理失敗；請聯絡管理員。") from exc
    return url
