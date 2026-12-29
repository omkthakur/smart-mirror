"""Provider registry: the configured provider is selected with SM_TRYON_PROVIDER (leffa | catvton | fashn)."""
from __future__ import annotations

from functools import lru_cache

from ..config import get_settings
from .base import ProviderStatus, TryOnAdapter, TryOnError
from .fashn import FashnAdapter
from .http_worker import HttpWorkerAdapter


@lru_cache
def all_adapters() -> dict[str, TryOnAdapter]:
    s = get_settings()
    return {
        "leffa": HttpWorkerAdapter(
            name="leffa", label="Leffa (local GPU)", url=s.leffa_worker_url,
            licence="MIT (code and weights)", commercial_use=True, steps=s.leffa_steps, fast=s.leffa_fast,
        ),
        "catvton": HttpWorkerAdapter(
            name="catvton", label="CatVTON (local GPU, evaluation only)", url=s.catvton_worker_url,
            licence="CC BY-NC-SA 4.0 – non-commercial only", commercial_use=False, steps=30,
        ),
        "fashn": FashnAdapter(s.fashn_api_key, s.fashn_base_url),
    }


def active_name() -> str:
    return get_settings().tryon_provider


def get_adapter(name: str | None = None) -> TryOnAdapter:
    name = name or active_name()
    adapters = all_adapters()
    if name not in adapters:
        raise TryOnError(f"Unknown try-on provider '{name}'. Choose one of: {', '.join(adapters)}.", retryable=False)
    return adapters[name]


def statuses() -> list[ProviderStatus]:
    return [a.status() for a in all_adapters().values()]
