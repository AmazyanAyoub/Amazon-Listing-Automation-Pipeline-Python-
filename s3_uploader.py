"""
S3 Uploader

- Reads parent SKUs from catalog.py
- Pairs each SKU with its sorted output folder in Output/
- Uploads PORTRAIT/ and LANDSCAPE/ subfolders to S3
- Returns url_map {placeholder_url: real_s3_url} — no file written
"""

from __future__ import annotations
import os
import sys

import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv
from urllib.parse import quote
from catalog import PLACEHOLDER, REGION as CATALOG_REGION

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = "Output"

AWS_ACCESS_KEY = os.environ.get("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION     = os.environ.get("AWS_REGION", CATALOG_REGION)
S3_BUCKET      = os.environ.get("S3_BUCKET_NAME", "")

UPLOAD_FOLDERS = {"PORTRAIT", "LANDSCAPE"}


# ── S3 ────────────────────────────────────────────────────────────────────────

def get_s3_client():
    if not AWS_ACCESS_KEY or not AWS_SECRET_KEY:
        print("ERROR: AWS_ACCESS_KEY_ID or AWS_SECRET_ACCESS_KEY not set in .env")
        sys.exit(1)
    if not S3_BUCKET:
        print("ERROR: S3_BUCKET_NAME not set in .env")
        sys.exit(1)
    return boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION,
    )


def upload_file(s3, local_path: str, s3_key: str) -> str | None:
    try:
        s3.upload_file(
            local_path, S3_BUCKET, s3_key,
            ExtraArgs={"ContentType": "image/jpeg"},
        )
        encoded_key = quote(s3_key)
        return f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{encoded_key}"
    except (ClientError, NoCredentialsError) as e:
        print(f"  ERROR uploading {s3_key}: {e}")
        return None

# ── Main ──────────────────────────────────────────────────────────────────────

# NEW
def upload_mockups(only_sku: str | None = None) -> dict[str, str]:
    s3        = get_s3_client()
    url_map:  dict[str, str] = {}

    if only_sku:
        image_folders = [only_sku]
    else:
        image_folders = sorted(
            d for d in os.listdir(OUTPUT_DIR)
            if os.path.isdir(os.path.join(OUTPUT_DIR, d))
        )
    if not image_folders:
        print(f"No output folders found in {OUTPUT_DIR}/")
        sys.exit(1)

    for img_folder in image_folders:
        sku             = img_folder
        img_folder_path = os.path.join(OUTPUT_DIR, img_folder)
        print(f"\n  {sku}  →  S3 prefix: {sku}")

        for orientation in UPLOAD_FOLDERS:
            orientation_path = os.path.join(img_folder_path, orientation)
            if not os.path.isdir(orientation_path):
                continue

            for frame_type in sorted(os.listdir(orientation_path)):
                frame_path = os.path.join(orientation_path, frame_type)
                if not os.path.isdir(frame_path):
                    continue

                for filename in sorted(os.listdir(frame_path)):
                    if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
                        continue

                    local_path = os.path.join(frame_path, filename)
                    s3_key     = f"{sku}/{orientation}/{frame_type}/{filename}"
                    real_url   = upload_file(s3, local_path, s3_key)

                    if real_url:
                        placeholder_url = (
                            f"https://{PLACEHOLDER}.s3.{CATALOG_REGION}.amazonaws.com/{s3_key}"
                        )
                        url_map[placeholder_url] = real_url
                        print(f"    Uploaded: {s3_key}")

    print(f"\nTotal uploaded: {len(url_map)} files.")
    return url_map

if __name__ == "__main__":
    result = upload_mockups()
    print(f"url_map has {len(result)} entries")
