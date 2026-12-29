"""File storage. Catalogue media is public shop merchandise; customer media lives in a private tree that is
only ever streamed through authorised endpoints and is deleted with its session."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from PIL import Image

from .config import get_settings
from .imaging import to_jpeg_bytes, to_png_bytes


def _safe_join(base: Path, rel: str) -> Path:
    p = (base / rel).resolve()
    if base.resolve() not in p.parents and p != base.resolve():
        raise ValueError("path escapes storage root")
    return p


def catalog_path(rel: str) -> Path:
    return _safe_join(get_settings().catalog_media_dir, rel)


def private_path(rel: str) -> Path:
    return _safe_join(get_settings().private_media_dir, rel)


def save_catalog_image(img: Image.Image, folder: str, *, png: bool = False) -> str:
    ext = "png" if png else "jpg"
    rel = f"{folder}/{uuid.uuid4().hex}.{ext}"
    p = catalog_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(to_png_bytes(img) if png else to_jpeg_bytes(img, 90))
    return rel


def delete_catalog_file(rel: str | None) -> None:
    if not rel:
        return
    try:
        catalog_path(rel).unlink(missing_ok=True)
    except ValueError:
        pass


def save_private_image(img: Image.Image, session_id: str, name: str, *, png: bool = False) -> str:
    rel = f"{session_id}/{name}.{'png' if png else 'jpg'}"
    p = private_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(to_png_bytes(img) if png else to_jpeg_bytes(img, 94))
    return rel


def save_private_bytes(data: bytes, session_id: str, filename: str) -> str:
    rel = f"{session_id}/{filename}"
    p = private_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return rel


def delete_session_files(session_id: str) -> None:
    shutil.rmtree(private_path(session_id), ignore_errors=True)


def media_type(path: Path) -> str:
    return {".png": "image/png", ".webp": "image/webp"}.get(path.suffix.lower(), "image/jpeg")
