"""Test configuration: an isolated data directory and database per test session.

The try-on adapter used here is a *test double* registered through jobs.set_adapter_override(). It exists only
in the test-suite to exercise the job pipeline deterministically; the application itself has no mock adapter.
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import threading
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

_tmp = Path(tempfile.mkdtemp(prefix="smart-mirror-test-"))
os.environ.update(
    SM_DATA_DIR=str(_tmp),
    SM_DATABASE_URL=f"sqlite:///{(_tmp / 'test.db').as_posix()}",
    SM_ADMIN_PASSWORD="test-admin-pass",
    SM_SECRET_KEY="test-secret",
    SM_TRYON_PROVIDER="leffa",
    SM_LEFFA_WORKER_URL="http://127.0.0.1:9",  # nothing listens here: the real adapter must report unavailable
    SM_SEED_SAMPLES="1",
    SM_PUBLIC_BASE_URL="http://kiosk.test",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app import jobs  # noqa: E402
from app.ai.base import ProviderStatus, TryOnAdapter, TryOnError, TryOnInput, TryOnOutput  # noqa: E402
from app.main import create_app  # noqa: E402


class TestDoubleAdapter(TryOnAdapter):
    """Deterministic stand-in for a try-on model (tests only)."""

    name = "test-double"
    label = "Test double"
    licence = "n/a"
    commercial_use = False
    kind = "test"

    def __init__(self) -> None:
        self.fail_next: TryOnError | None = None
        self.calls: list[TryOnInput] = []
        self.started = threading.Event()  # set when run() begins
        self.gate: threading.Event | None = None  # when set by a test, run() waits for it (simulates a slow GPU)

    def status(self) -> ProviderStatus:
        return ProviderStatus(self.name, self.label, True, "test", self.licence, False, self.kind)

    def run(self, inp: TryOnInput, progress) -> TryOnOutput:  # noqa: ANN001
        self.calls.append(inp)
        self.started.set()
        if self.gate is not None:
            self.gate.wait(10)
        progress("Test double running")
        if self.fail_next is not None:
            err, self.fail_next = self.fail_next, None
            raise err
        out = inp.person.copy()
        out.paste(inp.garment.resize((out.width // 3, out.height // 3)), (out.width // 3, out.height // 4))
        return TryOnOutput(out, {"model": "test-double"})


@pytest.fixture(scope="session")
def adapter() -> TestDoubleAdapter:
    return TestDoubleAdapter()


@pytest.fixture(scope="session")
def client(adapter: TestDoubleAdapter):
    app = create_app(start_workers=True)
    with TestClient(app) as c:
        yield c
    jobs.set_adapter_override(None)


@pytest.fixture()
def use_double(adapter: TestDoubleAdapter):
    jobs.set_adapter_override(adapter)
    yield adapter
    jobs.set_adapter_override(None)


def person_jpeg(w: int = 768, h: int = 1024) -> bytes:
    img = Image.new("RGB", (w, h), (205, 200, 192))
    d = ImageDraw.Draw(img)
    d.ellipse((w * 0.42, h * 0.08, w * 0.58, h * 0.2), fill=(180, 140, 120))
    d.rectangle((w * 0.36, h * 0.2, w * 0.64, h * 0.55), fill=(40, 60, 90))
    d.rectangle((w * 0.38, h * 0.55, w * 0.49, h * 0.92), fill=(30, 30, 35))
    d.rectangle((w * 0.51, h * 0.55, w * 0.62, h * 0.92), fill=(30, 30, 35))
    for i in range(0, w, 16):  # texture so the photo is not flagged as blurry
        d.line((i, 0, i, h), fill=(198, 193, 186))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


@pytest.fixture()
def session(client):
    r = client.post("/api/sessions")
    assert r.status_code == 201, r.text
    token = r.json()["token"]
    return {"X-Session-Token": token}


@pytest.fixture()
def session_with_photo(client, session):
    r = client.post("/api/sessions/me/photo", headers=session, files={"file": ("me.jpg", person_jpeg(), "image/jpeg")})
    assert r.status_code == 200, r.text
    return session


@pytest.fixture()
def admin(client):
    r = client.post("/api/admin/login", json={"password": "test-admin-pass"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
