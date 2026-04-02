import os
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings

UPLOAD_DIR = Path(settings.UPLOAD_DIR).resolve()


def ensure_upload_dir():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


async def save_upload(file: UploadFile, filename: str) -> str:
    """Save an uploaded file to local storage. Returns the full path."""
    ensure_upload_dir()
    dest = UPLOAD_DIR / filename
    content = await file.read()
    dest.write_bytes(content)
    return str(dest)


def get_upload_path(filename: str) -> str:
    return str(UPLOAD_DIR / filename)


def delete_upload(filename: str):
    path = UPLOAD_DIR / filename
    if path.exists():
        os.unlink(path)
