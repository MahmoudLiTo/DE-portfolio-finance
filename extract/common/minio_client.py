import os
from typing import Optional

import boto3


def get_s3_client():
    """
    Create a boto3 S3 client configured for MinIO.

    Assumes extract code runs on your host machine, so endpoint is typically:
      MINIO_ENDPOINT=http://localhost:9000

    Credentials come from:
      MINIO_ROOT_USER
      MINIO_ROOT_PASSWORD
    """
    endpoint = os.environ.get("MINIO_ENDPOINT", "http://localhost:9000")

    access_key = os.environ["MINIO_ROOT_USER"]
    secret_key = os.environ["MINIO_ROOT_PASSWORD"]

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )


def put_bytes(
    bucket: str,
    key: str,
    data: bytes,
    content_type: str = "application/octet-stream",
    cache_control: Optional[str] = None,
) -> None:
    """
    Upload raw bytes to MinIO as an object.

    Example:
      put_bytes("bronze", "polygon/ticker=SPY/date=2026-02-28/payload.json.gz", gz_bytes, "application/gzip")
    """
    s3 = get_s3_client()

    extra_args = {"ContentType": content_type}
    if cache_control:
        extra_args["CacheControl"] = cache_control

    s3.put_object(
        Bucket=bucket,
        Key=key.lstrip("/"),
        Body=data,
        **extra_args,
    )


def object_exists(bucket: str, key: str) -> bool:
    """
    Check if an object exists (useful for idempotency).
    """
    s3 = get_s3_client()
    try:
        s3.head_object(Bucket=bucket, Key=key.lstrip("/"))
        return True
    except Exception:
        return False
