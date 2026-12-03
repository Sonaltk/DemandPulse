
from pathlib import Path

import boto3

AWS_PROFILE = "demandpulse"
AWS_REGION = "ap-southeast-2"
BUCKET_NAME = "demandpulse-data-2026-uniqueid"


def get_s3_client():
    session = boto3.Session(
        profile_name=AWS_PROFILE,
        region_name=AWS_REGION
    )
    return session.client("s3")


def upload_file_to_s3(local_file: str, s3_key: str) -> str:
    """Upload a single file to S3."""

    file_path = Path(local_file)

    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    s3 = get_s3_client()

    s3.upload_file(
        str(file_path),
        BUCKET_NAME,
        s3_key,
        ExtraArgs={"ContentType": "text/csv"}
    )

    s3_uri = f"s3://{BUCKET_NAME}/{s3_key}"

    print(f"Uploaded: {s3_uri}")

    return s3_uri



def upload_directory_to_s3(
    local_dir: str,
    s3_prefix: str
) -> list[str]:
    """Replace the existing Parquet dataset in S3."""

    directory = Path(local_dir)

    if not directory.is_dir():
        raise NotADirectoryError(
            f"Directory not found: {directory}"
        )

    s3 = get_s3_client()
    s3_prefix = s3_prefix.rstrip("/") + "/"

    # 1. Find existing objects under this dataset prefix
    paginator = s3.get_paginator("list_objects_v2")

    objects_to_delete = []

    for page in paginator.paginate(
        Bucket=BUCKET_NAME,
        Prefix=s3_prefix
    ):
        for obj in page.get("Contents", []):
            objects_to_delete.append({"Key": obj["Key"]})

    # 2. Delete old dataset objects in batches
    for start in range(0, len(objects_to_delete), 1000):
        batch = objects_to_delete[start:start + 1000]

        s3.delete_objects(
            Bucket=BUCKET_NAME,
            Delete={"Objects": batch}
        )

    print(f"Removed {len(objects_to_delete)} old S3 objects.")

    # 3. Upload the current Parquet dataset
    uploaded_files = []

    for file_path in directory.rglob("*.parquet"):
        relative_path = file_path.relative_to(directory)

        s3_key = (
            f"{s3_prefix}"
            f"{relative_path.as_posix()}"
        )

        s3.upload_file(
            str(file_path),
            BUCKET_NAME,
            s3_key
        )

        uploaded_files.append(s3_key)
        print(f"Uploaded: {s3_key}")

    if not uploaded_files:
        raise ValueError(
            f"No Parquet files found in {directory}"
        )

    print(
        f"Successfully uploaded "
        f"{len(uploaded_files)} Parquet files."
    )

    return uploaded_files
