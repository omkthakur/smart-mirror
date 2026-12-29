from __future__ import annotations

from fastapi import APIRouter

from .. import __version__
from ..ai.registry import get_adapter

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    try:
        st = get_adapter().status()
        ai = {"provider": st.name, "available": st.available, "reason": st.reason}
    except Exception as e:  # noqa: BLE001
        ai = {"provider": None, "available": False, "reason": str(e)}
    return {"status": "ok", "version": __version__, "ai": ai}
