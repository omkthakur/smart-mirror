from __future__ import annotations

import io
import time
from datetime import timedelta

from PIL import Image

from app import jobs
from app.ai.base import TryOnError
from app.db import SessionLocal
from app.models import KioskSession, ShareLink, utcnow

from .conftest import person_jpeg


def wait_job(client, headers, job_id, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        j = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if j["status"] in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def first_garment(client, with_fabric=False):
    cat = client.get("/api/catalog").json()
    for g in cat["garments"]:
        if not with_fabric or g["fabric_ids"]:
            return g, cat
    raise AssertionError("no garment")


# ---------------------------------------------------------------------------- health / catalogue


def test_health_reports_unreachable_worker_honestly(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok"
    assert r["ai"]["provider"] == "leffa"
    assert r["ai"]["available"] is False
    assert "not reachable" in r["ai"]["reason"]


def test_catalog_seeded(client):
    cat = client.get("/api/catalog").json()
    names = {c["name"] for c in cat["categories"]}
    for expected in ("Shirts", "T-Shirts", "Sarees", "Lehengas", "Kurtas", "Jeans"):
        assert expected in names
    assert len(cat["garments"]) >= 7 and len(cat["fabrics"]) >= 6
    g = cat["garments"][0]
    assert g["variants"] and g["variants"][0]["image_url"].startswith("/media/catalog/")
    assert client.get(g["variants"][0]["image_url"]).status_code == 200


def test_public_fabric_preview(client):
    g, cat = first_garment(client, with_fabric=True)
    r = client.get(f"/api/fabric-preview?variant_id={g['variants'][0]['id']}&fabric_id={g['fabric_ids'][0]}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    other = next(f["id"] for f in cat["fabrics"] if f["id"] not in g["fabric_ids"]) if len(g["fabric_ids"]) < len(cat["fabrics"]) else None
    if other:
        assert client.get(f"/api/fabric-preview?variant_id={g['variants'][0]['id']}&fabric_id={other}").status_code == 404


# ---------------------------------------------------------------------------- sessions & photos


def test_session_token_required(client):
    assert client.get("/api/sessions/me/photo").status_code == 401
    assert client.get("/api/sessions/me/photo", headers={"X-Session-Token": "bogus"}).status_code == 401


def test_photo_validation(client, session):
    bad = client.post("/api/sessions/me/photo", headers=session, files={"file": ("x.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 422
    tiny = io.BytesIO()
    Image.new("RGB", (100, 100)).save(tiny, "PNG")
    r = client.post("/api/sessions/me/photo", headers=session, files={"file": ("t.png", tiny.getvalue(), "image/png")})
    assert r.status_code == 422 and "small" in r.json()["detail"].lower()
    ok = client.post("/api/sessions/me/photo", headers=session, files={"file": ("me.jpg", person_jpeg(), "image/jpeg")})
    assert ok.status_code == 200 and ok.json()["width"] == 768
    photo = client.get("/api/sessions/me/photo", headers=session)
    assert photo.status_code == 200 and "no-store" in photo.headers["cache-control"]


def test_tryon_requires_photo(client, session):
    g, _ = first_garment(client)
    r = client.post("/api/sessions/me/tryon", headers=session, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"]})
    assert r.status_code == 409


# ---------------------------------------------------------------------------- try-on jobs


def test_tryon_without_available_provider_fails_honestly(client, session_with_photo):
    """With no test double and no running worker, the job must fail – never produce a fake image."""
    g, _ = first_garment(client)
    r = client.post("/api/sessions/me/tryon", headers=session_with_photo, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"]})
    assert r.status_code == 202
    j = wait_job(client, session_with_photo, r.json()["id"])
    assert j["status"] == "failed" and j["has_result"] is False
    assert "worker" in j["error"].lower() or "reach" in j["error"].lower()
    assert client.get(f"/api/jobs/{j['id']}/result", headers=session_with_photo).status_code == 404


def test_tryon_lifecycle_with_fabric(client, session_with_photo, use_double):
    g, _ = first_garment(client, with_fabric=True)
    body = {"garment_id": g["id"], "variant_id": g["variants"][0]["id"], "fabric_id": g["fabric_ids"][0]}
    r = client.post("/api/sessions/me/tryon", headers=session_with_photo, json=body)
    assert r.status_code == 202
    j = wait_job(client, session_with_photo, r.json()["id"])
    assert j["status"] == "succeeded", j
    assert j["meta"]["fabric_applied"] is True and j["provider"] == "test-double"
    assert use_double.calls[-1].tryon_class in ("upper_body", "lower_body", "dresses")
    res = client.get(f"/api/jobs/{j['id']}/result", headers=session_with_photo)
    assert res.status_code == 200 and Image.open(io.BytesIO(res.content)).size[0] > 0
    gi = client.get(f"/api/jobs/{j['id']}/garment-input", headers=session_with_photo)
    assert gi.status_code == 200
    # another session cannot read this result
    other = {"X-Session-Token": client.post("/api/sessions").json()["token"]}
    assert client.get(f"/api/jobs/{j['id']}/result", headers=other).status_code == 404
    # save toggle
    s = client.post(f"/api/jobs/{j['id']}/save", headers=session_with_photo, json={"saved": True}).json()
    assert s["saved"] is True


def test_fabric_must_belong_to_garment(client, session_with_photo):
    cat = client.get("/api/catalog").json()
    g = next(x for x in cat["garments"] if len(x["fabric_ids"]) < len(cat["fabrics"]))
    foreign = next(f["id"] for f in cat["fabrics"] if f["id"] not in g["fabric_ids"])
    r = client.post("/api/sessions/me/tryon", headers=session_with_photo, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"], "fabric_id": foreign})
    assert r.status_code == 422


def test_failed_job_retry(client, session_with_photo, use_double):
    g, _ = first_garment(client)
    use_double.fail_next = TryOnError("GPU busy", retryable=True)
    r = client.post("/api/sessions/me/tryon", headers=session_with_photo, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"]})
    j = wait_job(client, session_with_photo, r.json()["id"])
    assert j["status"] == "failed" and j["retryable"] is True and j["error"] == "GPU busy"
    rr = client.post(f"/api/jobs/{j['id']}/retry", headers=session_with_photo)
    assert rr.status_code == 202
    j2 = wait_job(client, session_with_photo, j["id"])
    assert j2["status"] == "succeeded" and j2["attempts"] == 2
    assert client.post(f"/api/jobs/{j['id']}/retry", headers=session_with_photo).status_code == 409


def test_cancel_running_job_discards_result(client, session_with_photo, use_double):
    """An early-started try-on the customer no longer wants: the GPU run finishes but nothing is kept."""
    import threading
    g, _ = first_garment(client)
    use_double.started.clear()
    use_double.gate = threading.Event()
    try:
        r = client.post("/api/sessions/me/tryon", headers=session_with_photo, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"]})
        jid = r.json()["id"]
        assert use_double.started.wait(10)
        c = client.post(f"/api/jobs/{jid}/cancel", headers=session_with_photo)
        assert c.status_code == 200 and c.json()["status"] == "cancelled"
    finally:
        use_double.gate.set()
        use_double.gate = None
    assert jobs.wait_idle(10)
    j = client.get(f"/api/jobs/{jid}", headers=session_with_photo).json()
    assert j["status"] == "cancelled"
    assert client.get(f"/api/jobs/{jid}/result", headers=session_with_photo).status_code == 404
    # cancelling a finished job is a no-op, and other sessions cannot cancel it
    jid2 = _make_look(client, session_with_photo)
    assert client.post(f"/api/jobs/{jid2}/cancel", headers=session_with_photo).json()["status"] == "succeeded"
    other = {"X-Session-Token": client.post("/api/sessions").json()["token"]}
    assert client.post(f"/api/jobs/{jid2}/cancel", headers=other).status_code == 404


# ---------------------------------------------------------------------------- sharing & deletion


def _make_look(client, headers):
    g, _ = first_garment(client)
    r = client.post("/api/sessions/me/tryon", headers=headers, json={"garment_id": g["id"], "variant_id": g["variants"][0]["id"]})
    j = wait_job(client, headers, r.json()["id"])
    assert j["status"] == "succeeded"
    return j["id"]


def test_share_link_flow(client, session_with_photo, use_double):
    jid = _make_look(client, session_with_photo)
    r = client.post("/api/sessions/me/share", headers=session_with_photo, json={"job_ids": [jid]})
    assert r.status_code == 201, r.text
    share = r.json()
    assert share["url"].startswith("http://kiosk.test/s/") and "<svg" in share["qr_svg"]
    path = share["url"].replace("http://kiosk.test", "")
    page = client.get(path)
    assert page.status_code == 200 and "noindex" in page.text and jid in page.text
    img = client.get(f"{path}/img/{jid}?download=1")
    assert img.status_code == 200 and "attachment" in img.headers.get("content-disposition", "")
    assert client.get(path[:-4] + "abcd").status_code == 404  # wrong token
    # revoke
    assert client.post(f"/api/share/{share['share_id']}/revoke", headers=session_with_photo).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(f"{path}/img/{jid}").status_code == 404


def test_share_link_expiry(client, session_with_photo, use_double):
    jid = _make_look(client, session_with_photo)
    share = client.post("/api/sessions/me/share", headers=session_with_photo, json={"job_ids": [jid]}).json()
    with SessionLocal() as db:
        link = db.get(ShareLink, share["share_id"])
        link.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.get(share["url"].replace("http://kiosk.test", "")).status_code == 404


def test_customer_deletes_from_phone(client, session_with_photo, use_double):
    jid = _make_look(client, session_with_photo)
    share = client.post("/api/sessions/me/share", headers=session_with_photo, json={"job_ids": [jid]}).json()
    path = share["url"].replace("http://kiosk.test", "")
    r = client.post(f"{path}/delete", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/share-deleted"
    assert client.get(path).status_code == 404
    assert client.get("/api/sessions/me/photo", headers=session_with_photo).status_code in (401, 404)


def test_finish_keeps_only_shared_looks(client, session_with_photo, use_double):
    shared = _make_look(client, session_with_photo)
    unshared = _make_look(client, session_with_photo)
    share = client.post("/api/sessions/me/share", headers=session_with_photo, json={"job_ids": [shared]}).json()
    path = share["url"].replace("http://kiosk.test", "")
    assert client.delete("/api/sessions/me?keep_shared=true", headers=session_with_photo).status_code == 204
    # kiosk token no longer works, original photo gone
    assert client.get("/api/sessions/me/photo", headers=session_with_photo).status_code in (401, 404)
    # the shared look is still reachable from the phone, the unshared one is not
    assert client.get(f"{path}/img/{shared}").status_code == 200
    assert client.get(f"{path}/img/{unshared}").status_code == 404
    # janitor keeps the session while the link is live
    jobs.purge_expired()
    assert client.get(f"{path}/img/{shared}").status_code == 200


def test_finish_without_keep_erases_everything(client, session_with_photo, use_double):
    jid = _make_look(client, session_with_photo)
    share = client.post("/api/sessions/me/share", headers=session_with_photo, json={"job_ids": [jid]}).json()
    assert client.delete("/api/sessions/me", headers=session_with_photo).status_code == 204
    assert client.get(share["url"].replace("http://kiosk.test", "")).status_code == 404


def test_purge_expired_sessions(client, session_with_photo):
    sid = client.get("/api/sessions/me/jobs", headers=session_with_photo)
    assert sid.status_code == 200
    with SessionLocal() as db:
        for s in db.query(KioskSession).filter(KioskSession.ended_at.is_(None)).all():
            s.expires_at = utcnow() - timedelta(minutes=5)
        db.commit()
    assert jobs.purge_expired() >= 1
    assert client.get("/api/sessions/me/photo", headers=session_with_photo).status_code == 401


def test_job_history_survives_purge_without_images(client, session_with_photo, use_double, admin):
    jid = _make_look(client, session_with_photo)
    client.delete("/api/sessions/me", headers=session_with_photo)
    with SessionLocal() as db:
        for s in db.query(KioskSession).all():
            s.ended_at = utcnow() - timedelta(minutes=5)
        db.commit()
    jobs.purge_expired()
    from app.models import TryOnJob

    with SessionLocal() as db:
        j = db.get(TryOnJob, jid)
        assert j is not None and j.session_id is None and j.result_path is None and j.status == "succeeded"
    assert any(x["id"] == jid for x in client.get("/api/admin/jobs", headers=admin).json())
    assert client.get("/api/admin/system", headers=admin).json()["typical_seconds"] is not None


# ---------------------------------------------------------------------------- admin


def test_admin_auth(client):
    assert client.post("/api/admin/login", json={"password": "wrong"}).status_code == 401
    assert client.get("/api/admin/system").status_code == 401
    assert client.get("/api/admin/system", headers={"Authorization": "Bearer admin.1.x.y"}).status_code == 401


def test_admin_system(client, admin):
    s = client.get("/api/admin/system", headers=admin).json()
    assert {p["name"] for p in s["providers"]} >= {"leffa", "catvton", "fashn"}
    assert next(p for p in s["providers"] if p["name"] == "leffa")["commercial_use"] is True
    assert next(p for p in s["providers"] if p["name"] == "catvton")["commercial_use"] is False
    assert client.get("/api/admin/events", headers=admin).status_code == 200


def test_admin_catalog_crud(client, admin):
    c = client.post("/api/admin/categories", headers=admin, json={"name": "Waistcoats", "tryon_class": "upper_body"})
    assert c.status_code == 201
    cid = c.json()["id"]
    assert client.post("/api/admin/categories", headers=admin, json={"name": "Bad", "tryon_class": "hat"}).status_code == 422
    # fabric upload
    sw = io.BytesIO()
    Image.new("RGB", (400, 400), (120, 30, 40)).save(sw, "PNG")
    f = client.post("/api/admin/fabrics", headers=admin, data={"name": "Velvet", "kind": "fabric", "material": "Cotton velvet", "tile_scale": "0.3"},
                    files={"file": ("v.png", sw.getvalue(), "image/png")})
    assert f.status_code == 201, f.text
    fid = f.json()["id"]
    # garment + variant
    g = client.post("/api/admin/garments", headers=admin, json={"category_id": cid, "name": "Nehru Vest", "price": "2999", "fabric_ids": [fid], "details": {"Fit": "Slim"}})
    assert g.status_code == 201, g.text
    gid = g.json()["id"]
    # garment without photos is hidden from the kiosk
    assert gid not in [x["id"] for x in client.get("/api/catalog").json()["garments"]]
    ph = io.BytesIO()
    Image.new("RGB", (600, 800), (240, 240, 240)).save(ph, "JPEG")
    v = client.post(f"/api/admin/garments/{gid}/variants", headers=admin, data={"name": "Black", "color_hex": "#111111"},
                    files={"file": ("g.jpg", ph.getvalue(), "image/jpeg")})
    assert v.status_code == 201, v.text
    cat = client.get("/api/catalog").json()
    kg = next(x for x in cat["garments"] if x["id"] == gid)
    assert kg["fabric_ids"] == [fid] and kg["details"] == {"Fit": "Slim"}
    prev = client.get(f"/api/admin/fabric-preview?variant_id={kg['variants'][0]['id']}&fabric_id={fid}", headers=admin)
    assert prev.status_code == 200
    # store branding
    st = client.put("/api/admin/store", headers=admin, json={"name": "Test Store", "accent_color": "#aabbcc"})
    assert st.status_code == 200 and st.json()["accent_color"] == "#aabbcc"
    assert client.put("/api/admin/store", headers=admin, json={"accent_color": "red"}).status_code == 422
    assert client.get("/api/kiosk/config").json()["store"]["name"] == "Test Store"
    # cleanup
    assert client.delete(f"/api/admin/garments/{gid}", headers=admin).status_code == 204
    assert client.delete(f"/api/admin/fabrics/{fid}", headers=admin).status_code == 204
    assert client.delete(f"/api/admin/categories/{cid}", headers=admin).status_code == 204


def test_sample_catalogue_refresh_keeps_store_garments(client):
    """An older sample set is swapped for the current one; garments the store added are never touched."""
    from sqlalchemy import select

    from app.catalog_data import GARMENTS, SAMPLE_COLLECTION
    from app.db import SessionLocal
    from app.models import Category, Garment, Store
    from app.seed import refresh_sample_garments

    with SessionLocal() as db:
        store = db.scalar(select(Store))
        samples = db.scalars(select(Garment).where(Garment.is_sample.is_(True))).all()
        assert len(samples) == len(GARMENTS) and all(g.collection == SAMPLE_COLLECTION for g in samples)
        assert all(len(g.variants) >= 2 for g in samples)
        assert refresh_sample_garments(db, store) == 0           # already current: nothing happens
        cat = db.scalar(select(Category).where(Category.slug == "shirts"))
        db.add(Garment(store_id=store.id, category_id=cat.id, name="Store's own shirt", is_sample=False))
        old = samples[0]
        old.collection = "Sample collection"                    # pretend the samples are from an older release
        db.commit()
        old_id = old.id
        assert refresh_sample_garments(db, store) == len(GARMENTS)
        assert db.get(Garment, old_id) is None
        assert db.scalar(select(Garment).where(Garment.name == "Store's own shirt")) is not None
        assert len(db.scalars(select(Garment).where(Garment.is_sample.is_(True))).all()) == len(GARMENTS)
