from functools import lru_cache
from io import BytesIO
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings


def process_avatar_image(file_bytes: bytes, size: int = 256) -> bytes:
    try:
        with Image.open(BytesIO(file_bytes)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"} or image.width * image.height > 16_000_000:
                raise ValueError("Unsupported image format or dimensions")
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            image = ImageOps.fit(image, (size, size), method=Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="WEBP", quality=80, method=4)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid avatar image") from exc


def _build_s3_client(endpoint_url: str):
    if not settings.S3_ACCESS_KEY or not settings.S3_SECRET_KEY:
        raise RuntimeError("S3_ACCESS_KEY and S3_SECRET_KEY must be configured")
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


@lru_cache
def _internal_client():
    return _build_s3_client(settings.S3_ENDPOINT_URL)


@lru_cache
def _public_client():
    public_url = getattr(settings, "S3_PUBLIC_ENDPOINT_URL", None) or settings.S3_ENDPOINT_URL
    return _build_s3_client(public_url)


def ensure_bucket_exists() -> None:
    client = _internal_client()
    try:
        client.head_bucket(Bucket=settings.S3_BUCKET_NAME)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"404", "NoSuchBucket", "NotFound"}:
            raise
        args = {"Bucket": settings.S3_BUCKET_NAME}
        if settings.S3_REGION != "us-east-1":
            args["CreateBucketConfiguration"] = {"LocationConstraint": settings.S3_REGION}
        client.create_bucket(**args)
    try:
        rules = client.get_bucket_cors(Bucket=settings.S3_BUCKET_NAME)["CORSRules"]
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "NoSuchCORSConfiguration":
            raise
        rules = []
    preview_rule = {
        "ID": "form3d-preview",
        "AllowedMethods": ["GET", "HEAD"],
        "AllowedOrigins": ["*"],
        "AllowedHeaders": ["*"],
        "MaxAgeSeconds": 300,
    }
    if preview_rule not in rules:
        rules = [rule for rule in rules if rule.get("ID") != preview_rule["ID"]]
        client.put_bucket_cors(
            Bucket=settings.S3_BUCKET_NAME,
            CORSConfiguration={"CORSRules": [*rules, preview_rule]},
        )


def upload_file_to_s3(file_bytes: bytes, object_key: str, content_type: str) -> None:
    ensure_bucket_exists()
    _internal_client().put_object(
        Bucket=settings.S3_BUCKET_NAME, Key=object_key, Body=file_bytes, ContentType=content_type
    )


def delete_file_from_s3(object_key: str) -> None:
    _internal_client().delete_object(Bucket=settings.S3_BUCKET_NAME, Key=object_key)


def generate_presigned_download_url(object_key: str, filename: str, expires_in: int = 300) -> str:
    return _public_client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.S3_BUCKET_NAME,
            "Key": object_key,
            "ResponseContentDisposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}",
        },
        ExpiresIn=expires_in,
    )


def generate_presigned_preview_url(object_key: str, expires_in: int = 300) -> str:
    return _generate_presigned_get_url(object_key, expires_in)


def generate_presigned_thumbnail_url(object_key: str, expires_in: int = 3600) -> str:
    return _generate_presigned_get_url(object_key, expires_in)


def _generate_presigned_get_url(object_key: str, expires_in: int) -> str:
    return _public_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.S3_BUCKET_NAME, "Key": object_key},
        ExpiresIn=expires_in,
    )