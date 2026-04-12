import os

import boto3


def get_s3_client():
    """
    Create a boto3 S3 client configured for MinIO from inside the Docker network.

    Endpoint resolution order:
      1. MINIO_INTERNAL_ENDPOINT for container-to-container traffic
      2. MINIO_ENDPOINT for local fallback
      3. http://minio:9000 as a final fallback
    """
    endpoint = os.environ.get(
        "MINIO_INTERNAL_ENDPOINT",
        os.environ.get("MINIO_ENDPOINT", "http://minio:9000"),
    )

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ["MINIO_ROOT_USER"],
        aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )
