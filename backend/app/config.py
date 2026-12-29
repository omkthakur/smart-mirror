"""Backend configuration. Every value can be overridden with an environment variable (see backend/.env.example).

Secrets (admin password, signing key, provider API keys) are only ever read on the server; nothing here is
sent to the browser except through the explicit public-config endpoint, which exposes no secrets.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines); real environment variables take precedence."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def _secret_key(data_dir: Path) -> str:
    """Signing key for share links. Taken from SM_SECRET_KEY or generated once and kept in the data dir."""
    explicit = _env("SM_SECRET_KEY")
    if explicit:
        return explicit
    data_dir.mkdir(parents=True, exist_ok=True)
    key_file = data_dir / ".secret_key"
    if key_file.is_file():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    key_file.write_text(key, encoding="utf-8")
    return key


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    database_url: str
    secret_key: str
    admin_password: str
    public_base_url: str
    cors_origins: tuple[str, ...]
    session_ttl_minutes: int
    share_ttl_hours: int
    max_upload_mb: int
    tryon_provider: str
    leffa_worker_url: str
    leffa_steps: int
    leffa_fast: bool
    catvton_worker_url: str
    fashn_api_key: str
    fashn_base_url: str
    seed_samples: bool
    worker_threads: int = 1
    extra: dict = field(default_factory=dict)

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"

    @property
    def catalog_media_dir(self) -> Path:
        """Store catalogue imagery (garments, fabrics, logos): served publicly – it is shop merchandise."""
        return self.media_dir / "catalog"

    @property
    def private_media_dir(self) -> Path:
        """Customer photographs and generated results: never served statically."""
        return self.media_dir / "private"


@lru_cache
def get_settings() -> Settings:
    _load_dotenv(BACKEND_DIR / ".env")
    data_dir = Path(_env("SM_DATA_DIR") or (BACKEND_DIR / "data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        data_dir=data_dir,
        database_url=_env("SM_DATABASE_URL") or f"sqlite:///{(data_dir / 'smart_mirror.db').as_posix()}",
        secret_key=_secret_key(data_dir),
        admin_password=_env("SM_ADMIN_PASSWORD"),
        public_base_url=_env("SM_PUBLIC_BASE_URL").rstrip("/"),
        cors_origins=tuple(o.strip() for o in _env("SM_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()),
        session_ttl_minutes=int(_env("SM_SESSION_TTL_MINUTES", "30")),
        share_ttl_hours=int(_env("SM_SHARE_TTL_HOURS", "24")),
        max_upload_mb=int(_env("SM_MAX_UPLOAD_MB", "15")),
        tryon_provider=_env("SM_TRYON_PROVIDER", "leffa").lower(),
        leffa_worker_url=_env("SM_LEFFA_WORKER_URL", "http://127.0.0.1:8100").rstrip("/"),
        leffa_steps=max(10, min(60, int(_env("SM_LEFFA_STEPS", "15")))),
        leffa_fast=_env("SM_LEFFA_FAST", "true").lower() in ("1", "true", "yes", "on"),
        catvton_worker_url=_env("SM_CATVTON_WORKER_URL").rstrip("/"),
        fashn_api_key=_env("SM_FASHN_API_KEY"),
        fashn_base_url=_env("SM_FASHN_BASE_URL", "https://api.fashn.ai/v1").rstrip("/"),
        seed_samples=_env("SM_SEED_SAMPLES", "1") not in ("0", "false", "no"),
    )
