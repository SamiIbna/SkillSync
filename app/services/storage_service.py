import os
from typing import Optional

from flask import current_app, redirect, send_from_directory

try:
    import boto3
except Exception:  # pragma: no cover
    boto3 = None


def _s3_client():
    if boto3 is None:
        raise RuntimeError("boto3 is not installed")
    region = current_app.config.get("S3_REGION", "us-east-1")
    return boto3.client("s3", region_name=region)


def save_cv(file_obj, object_name: str) -> str:
    provider = current_app.config.get("STORAGE_PROVIDER", "local")
    if provider == "s3":
        bucket = current_app.config.get("S3_BUCKET", "").strip()
        if not bucket:
            raise RuntimeError("S3_BUCKET is required when STORAGE_PROVIDER=s3")

        key = f"cvs/{object_name}"
        client = _s3_client()
        client.upload_fileobj(
            file_obj,
            bucket,
            key,
            ExtraArgs={"ContentType": "application/pdf"},
        )
        return f"s3:{key}"

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    path = os.path.join(upload_dir, object_name)
    file_obj.save(path)
    return f"local:{object_name}"


def delete_cv(storage_ref: Optional[str]):
    if not storage_ref:
        return

    if storage_ref.startswith("s3:"):
        bucket = current_app.config.get("S3_BUCKET", "").strip()
        key = storage_ref.split(":", 1)[1]
        if bucket and key:
            try:
                _s3_client().delete_object(Bucket=bucket, Key=key)
            except Exception:
                current_app.logger.exception("Failed to delete S3 CV object")
        return

    if storage_ref.startswith("local:"):
        filename = storage_ref.split(":", 1)[1]
    else:
        filename = storage_ref
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    if os.path.exists(path):
        os.remove(path)


def cv_download_response(storage_ref: str, download_name: str):
    if storage_ref.startswith("s3:"):
        bucket = current_app.config.get("S3_BUCKET", "").strip()
        key = storage_ref.split(":", 1)[1]
        if not bucket:
            raise RuntimeError("S3_BUCKET is required when STORAGE_PROVIDER=s3")
        url = _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key, "ResponseContentDisposition": f"attachment; filename={download_name}"},
            ExpiresIn=300,
        )
        return redirect(url)

    if storage_ref.startswith("local:"):
        filename = storage_ref.split(":", 1)[1]
    else:
        filename = storage_ref
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename, as_attachment=True, download_name=download_name)
