"""FASHN hosted try-on API (commercial licence on paid plans). Requires SM_FASHN_API_KEY.

Request flow per the public docs (docs.fashn.ai): POST {base}/run -> {"id"}; poll GET {base}/status/{id}
until "completed" / "failed". Images are sent inline as base64 data URIs, results requested as base64 so no
customer image is left on a CDN by our request (FASHN still keeps request records; see AI_MODEL_EVALUATION.md).
"""
from __future__ import annotations

import base64
import io
import os
import time

import httpx
from PIL import Image

from ..imaging import limit_size, to_jpeg_bytes
from .base import ProgressFn, ProviderStatus, TryOnAdapter, TryOnError, TryOnInput, TryOnOutput


def _data_uri(img: Image.Image) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(to_jpeg_bytes(limit_size(img, 2048), 92)).decode()


class FashnAdapter(TryOnAdapter):
    name = "fashn"
    label = "FASHN API (hosted)"
    licence = "Commercial API terms (paid credits)"
    commercial_use = True
    kind = "hosted-api"

    def __init__(self, api_key: str, base_url: str):
        self.api_key, self.base_url = api_key, base_url
        self.model_name = os.environ.get("SM_FASHN_MODEL", "tryon-max")

    def status(self) -> ProviderStatus:
        base = dict(name=self.name, label=self.label, licence=self.licence, commercial_use=self.commercial_use, kind=self.kind)
        if not self.api_key:
            return ProviderStatus(available=False, reason="SM_FASHN_API_KEY is not set.", **base)
        return ProviderStatus(available=True, reason="API key configured (connectivity checked per request).", details={"model": self.model_name}, **base)

    def run(self, inp: TryOnInput, progress: ProgressFn) -> TryOnOutput:
        if not self.api_key:
            raise TryOnError("FASHN API key not configured.", retryable=False)
        headers = {"Authorization": f"Bearer {self.api_key}"}
        body = {
            "model_name": self.model_name,
            "inputs": {
                "model_image": _data_uri(inp.person),
                "product_image": _data_uri(inp.garment),
                "output_format": "png",
                "return_base64": True,
            },
        }
        t0 = time.perf_counter()
        with httpx.Client(timeout=60, headers=headers) as c:
            progress("Uploading to FASHN")
            r = c.post(f"{self.base_url}/run", json=body)
            if r.status_code != 200:
                raise TryOnError(f"FASHN rejected the request ({r.status_code}): {r.text[:300]}", retryable=r.status_code >= 500 or r.status_code == 429)
            pred_id = r.json().get("id")
            if not pred_id:
                raise TryOnError(f"FASHN returned no prediction id: {r.text[:300]}")
            progress("Generating on FASHN")
            deadline = time.time() + 240
            while time.time() < deadline:
                time.sleep(2)
                s = c.get(f"{self.base_url}/status/{pred_id}")
                if s.status_code != 200:
                    continue
                js = s.json()
                state = js.get("status")
                if state == "completed":
                    out = (js.get("output") or [None])[0]
                    if not out:
                        raise TryOnError("FASHN completed without an output image.")
                    if out.startswith("data:"):
                        raw = base64.b64decode(out.split(",", 1)[1])
                    elif out.startswith("http"):
                        raw = c.get(out).content
                    else:
                        raw = base64.b64decode(out)
                    img = Image.open(io.BytesIO(raw)).convert("RGB")
                    return TryOnOutput(img, {"provider": self.name, "model": self.model_name, "prediction_id": pred_id, "roundtrip_seconds": round(time.perf_counter() - t0, 2)})
                if state in ("failed", "canceled"):
                    err = js.get("error") or {}
                    raise TryOnError(f"FASHN generation failed: {err.get('message') or err}", retryable=False)
            raise TryOnError("FASHN generation timed out.")
