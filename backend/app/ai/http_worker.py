"""Adapter for a local GPU inference worker (see ai_worker/). The worker hosts an open-source try-on model
(Leffa by default, CatVTON optionally) behind a tiny HTTP protocol:

    GET  /health  -> {"ready": bool, "loading": bool, "model": str, "device": str, "error": str|null, ...}
    POST /tryon   multipart: person, garment (image files), category, seed, steps -> image/png
"""
from __future__ import annotations

import io
import time

import httpx
from PIL import Image

from ..imaging import to_png_bytes
from .base import ProgressFn, ProviderStatus, TryOnAdapter, TryOnError, TryOnInput, TryOnOutput


class HttpWorkerAdapter(TryOnAdapter):
    kind = "local-gpu"

    def __init__(self, *, name: str, label: str, url: str, licence: str, commercial_use: bool, steps: int = 30,
                 fast: bool = False):
        self.name, self.label, self.url = name, label, url
        self.licence, self.commercial_use, self.steps, self.fast = licence, commercial_use, steps, fast

    def _health(self) -> dict:
        r = httpx.get(f"{self.url}/health", timeout=3)
        r.raise_for_status()
        return r.json()

    def status(self) -> ProviderStatus:
        base = dict(name=self.name, label=self.label, licence=self.licence, commercial_use=self.commercial_use, kind=self.kind)
        if not self.url:
            return ProviderStatus(available=False, reason="Worker URL not configured.", **base)
        try:
            h = self._health()
        except Exception as e:  # noqa: BLE001
            return ProviderStatus(available=False, reason=f"Inference worker not reachable at {self.url} ({type(e).__name__}). Start it with scripts/start-ai-worker.ps1.", **base)
        if h.get("error"):
            return ProviderStatus(available=False, reason=f"Worker error: {h['error']}", details=h, **base)
        if not h.get("ready"):
            return ProviderStatus(available=False, reason="Model is loading on the worker." if h.get("loading") else "Worker not ready.", details=h, **base)
        return ProviderStatus(available=True, reason="ready", details=h, **base)

    def run(self, inp: TryOnInput, progress: ProgressFn) -> TryOnOutput:
        st = self.status()
        if not st.available:
            raise TryOnError(st.reason, retryable=True)
        progress(f"Generating with {self.label} on {st.details.get('device', 'GPU')}")
        files = {
            "person": ("person.png", to_png_bytes(inp.person), "image/png"),
            "garment": ("garment.png", to_png_bytes(inp.garment), "image/png"),
        }
        data = {"category": inp.tryon_class, "steps": str(self.steps), "seed": str(inp.seed if inp.seed is not None else 42),
                "fast": "1" if self.fast else "0"}
        t0 = time.perf_counter()
        try:
            r = httpx.post(f"{self.url}/tryon", files=files, data=data, timeout=httpx.Timeout(900, connect=5))
        except httpx.HTTPError as e:
            raise TryOnError(f"Inference worker request failed: {type(e).__name__}: {e}") from e
        if r.status_code != 200:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise TryOnError(f"Inference worker returned {r.status_code}: {str(detail)[:400]}", retryable=r.status_code >= 500)
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        meta = {
            "provider": self.name,
            "model": r.headers.get("x-model") or st.details.get("model"),
            "device": st.details.get("device"),
            "inference_seconds": float(r.headers.get("x-inference-seconds", "0") or 0),
            "roundtrip_seconds": round(time.perf_counter() - t0, 2),
            "steps": self.steps,
            "fast": self.fast,
        }
        return TryOnOutput(img, meta)
