from functools import lru_cache
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings


@lru_cache
def _client():
    if not settings.S3_ACCESS_KEY or not settings.S3_SECRET_KEY:
        raise RuntimeError("S3_ACCESS_KEY and S3_SECRET_KEY must be configured")
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def ensure_bucket_exists() -> None:
    client = _client()
    try:
        client.head_bucket(Bucket=settings.S3_BUCKET_NAME)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"404", "NoSuchBucket", "NotFound"}:
            raise
        args = {"Bucket": settings.S3_BUCKET_NAME}
        if settings.S3_REGION != "us-east-1":
            args["CreateBucketConfiguration"] = {"LocationConstraint": settings.S3_REGION}
        client.create_bucket(**args)


def upload_file_to_s3(file_bytes: bytes, object_key: str, content_type: str) -> None:
    ensure_bucket_exists()
    _client().put_object(
        Bucket=settings.S3_BUCKET_NAME, Key=object_key, Body=file_bytes, ContentType=content_type
    )


def delete_file_from_s3(object_key: str) -> None:
    _client().delete_object(Bucket=settings.S3_BUCKET_NAME, Key=object_key)


def generate_presigned_download_url(object_key: str, filename: str, expires_in: int = 300) -> str:
    return _client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.S3_BUCKET_NAME,
            "Key": object_key,
            "ResponseContentDisposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}",
        },
        ExpiresIn=expires_in,
    )
