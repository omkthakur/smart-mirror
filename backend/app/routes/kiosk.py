"""Customer-facing kiosk API."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import jobs
from ..ai.registry import get_adapter
from ..config import Settings, get_settings
from ..db import get_db
from ..imaging import ImageValidationError, assess_person_photo, limit_size, load_image
from ..models import Category, Fabric, Garment, GarmentVariant, KioskSession, Store, TryOnJob, as_utc, utcnow
from ..security import hash_token, new_token
from ..serializers import category_dict, fabric_dict, garment_dict, job_dict, store_dict
from ..storage import delete_session_files, media_type, private_path, save_private_image

router = APIRouter(prefix="/api", tags=["kiosk"])


def current_store(db: Session) -> Store:
    store = db.scalar(select(Store).order_by(Store.id))
    if store is None:
        raise HTTPException(503, "No store configured.")
    return store


def require_session(
    x_session_token: str = Header(default=""), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> KioskSession:
    if not x_session_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing session token")
    s = db.scalar(select(KioskSession).where(KioskSession.token_hash == hash_token(x_session_token, settings)))
    if s is None or s.ended_at is not None or as_utc(s.expires_at) < utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    # sliding expiry while the customer is active
    s.expires_at = utcnow() + timedelta(minutes=settings.session_ttl_minutes)
    db.commit()
    return s


@router.get("/kiosk/config")
def kiosk_config(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    store = current_store(db)
    try:
        st = get_adapter().status()
        provider = {"name": st.name, "label": st.label, "available": st.available, "reason": st.reason}
    except Exception as e:  # noqa: BLE001
        provider = {"name": settings.tryon_provider, "label": settings.tryon_provider, "available": False, "reason": str(e)}
    return {"store": store_dict(store), "provider": provider, "session_ttl_minutes": settings.session_ttl_minutes,
            "share_ttl_hours": settings.share_ttl_hours, "max_upload_mb": settings.max_upload_mb}


@router.get("/catalog")
def catalog(db: Session = Depends(get_db)):
    store = current_store(db)
    cats = db.scalars(select(Category).where(Category.store_id == store.id, Category.active).order_by(Category.sort_order, Category.name)).all()
    garments = db.scalars(
        select(Garment).where(Garment.store_id == store.id, Garment.active)
        .options(selectinload(Garment.variants), selectinload(Garment.fabrics))
        .order_by(Garment.sort_order, Garment.name)
    ).all()
    garments = [g for g in garments if g.variants]
    counts: dict[int, int] = {}
    for g in garments:
        counts[g.category_id] = counts.get(g.category_id, 0) + 1
    fabrics = db.scalars(select(Fabric).where(Fabric.store_id == store.id, Fabric.active).order_by(Fabric.name)).all()
    active_cat_ids = {c.id for c in cats}
    return {
        "categories": [category_dict(c, counts.get(c.id, 0)) for c in cats],
        "garments": [garment_dict(g) | {"fabric_ids": sorted(f.id for f in g.fabrics if f.active)} for g in garments if g.category_id in active_cat_ids],
        "fabrics": [fabric_dict(f) for f in fabrics],
    }


@router.get("/fabric-preview")
def fabric_preview(variant_id: int, fabric_id: int, db: Session = Depends(get_db)):
    """Catalogue-only preview: the garment product photo re-textured with a fabric swatch (no customer data)."""
    from fastapi.responses import Response

    from ..imaging import to_jpeg_bytes

    v, f = db.get(GarmentVariant, variant_id), db.get(Fabric, fabric_id)
    if v is None or f is None or not f.active or f not in v.garment.fabrics:
        raise HTTPException(404, "Not available")
    img = limit_size(jobs.prepare_garment_image(v, f), 900)
    return Response(to_jpeg_bytes(img, 86), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@router.post("/sessions", status_code=201)
def create_session(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    store = current_store(db)
    token = new_token()
    s = KioskSession(token_hash=hash_token(token, settings), store_id=store.id,
                     expires_at=utcnow() + timedelta(minutes=settings.session_ttl_minutes))
    db.add(s)
    db.commit()
    return {"session_id": s.id, "token": token, "expires_at": as_utc(s.expires_at).isoformat()}


@router.delete("/sessions/me", status_code=204)
def end_session(keep_shared: bool = False, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    """Customer finished. The original photo and every unshared result are deleted immediately.

    keep_shared=true keeps only the results behind a live QR link (until that link expires or the customer
    deletes them from their phone); otherwise all links are revoked and everything is erased.
    """
    from ..models import ShareLink
    from ..storage import private_path as _pp

    now = utcnow()
    links = db.scalars(select(ShareLink).where(ShareLink.session_id == session.id)).all()
    shared: set[str] = set()
    for link in links:
        if keep_shared and not link.revoked and as_utc(link.expires_at) > now:
            shared.update(link.job_ids)
        else:
            link.revoked = True
    session.ended_at = now
    if session.photo_path:
        _pp(session.photo_path).unlink(missing_ok=True)
    session.photo_path = None
    for j in session.jobs:
        if j.status in ("queued", "preparing"):
            j.status, j.stage_message = "cancelled", "Cancelled"
        if j.garment_input_path:
            _pp(j.garment_input_path).unlink(missing_ok=True)
            j.garment_input_path = None
        if j.id not in shared and j.result_path:
            _pp(j.result_path).unlink(missing_ok=True)
            j.result_path = None
    db.commit()
    if not shared:
        delete_session_files(session.id)


@router.post("/sessions/me/photo")
async def upload_photo(file: UploadFile = File(...), session: KioskSession = Depends(require_session),
                       db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        v = load_image(data, max_bytes=settings.max_upload_mb * 1024 * 1024, min_size=(384, 512))
    except ImageValidationError as e:
        raise HTTPException(422, str(e)) from e
    img = limit_size(v.image, 2048)
    warnings = assess_person_photo(img)
    rel = save_private_image(img, session.id, "photo")
    session.photo_path, session.photo_width, session.photo_height = rel, img.width, img.height
    db.commit()
    return {"width": img.width, "height": img.height, "warnings": warnings}


@router.get("/sessions/me/photo")
def get_photo(session: KioskSession = Depends(require_session)):
    if not session.photo_path:
        raise HTTPException(404, "No photo captured yet")
    p = private_path(session.photo_path)
    return FileResponse(p, media_type=media_type(p), headers={"Cache-Control": "no-store"})


class TryOnRequest(BaseModel):
    garment_id: int
    variant_id: int
    fabric_id: int | None = None


@router.post("/sessions/me/tryon", status_code=202)
def create_tryon(body: TryOnRequest, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    if not session.photo_path:
        raise HTTPException(409, "Capture and confirm a photo first.")
    garment = db.get(Garment, body.garment_id)
    variant = db.get(GarmentVariant, body.variant_id)
    if garment is None or not garment.active or variant is None or variant.garment_id != garment.id:
        raise HTTPException(404, "Garment not found")
    fabric = None
    if body.fabric_id is not None:
        fabric = db.get(Fabric, body.fabric_id)
        if fabric is None or not fabric.active or fabric not in garment.fabrics:
            raise HTTPException(422, "That fabric is not available for this garment.")
    active = db.scalar(select(func.count()).select_from(TryOnJob).where(
        TryOnJob.session_id == session.id, TryOnJob.status.in_(("queued", "preparing", "generating", "finishing"))))
    if active and active >= 2:
        raise HTTPException(429, "Please wait for your current try-on to finish.")
    name = garment.name + (f" – {variant.name}" if variant.name else "") + (f" in {fabric.name}" if fabric else "")
    job = TryOnJob(session_id=session.id, garment_id=garment.id, variant_id=variant.id, fabric_id=fabric.id if fabric else None,
                   garment_name=name, tryon_class=garment.category.tryon_class)
    db.add(job)
    db.commit()
    jobs.enqueue(job.id)
    return job_dict(job, position=jobs.queue_position(db, job), typical=jobs.typical_seconds(db, None))


def _own_job(job_id: str, session: KioskSession, db: Session) -> TryOnJob:
    job = db.get(TryOnJob, job_id)
    if job is None or job.session_id != session.id:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/sessions/me/jobs")
def list_jobs(session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    js = db.scalars(select(TryOnJob).where(TryOnJob.session_id == session.id).order_by(TryOnJob.created_at)).all()
    return [job_dict(j) for j in js]


@router.get("/jobs/{job_id}")
def get_job(job_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    job = _own_job(job_id, session, db)
    return job_dict(job, position=jobs.queue_position(db, job), typical=jobs.typical_seconds(db, job.provider or None))


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    job = _own_job(job_id, session, db)
    if job.status != "failed":
        raise HTTPException(409, "Only failed jobs can be retried.")
    job.status, job.stage_message, job.error, job.created_at = "queued", "Waiting in queue", None, utcnow()
    db.commit()
    jobs.enqueue(job.id)
    return job_dict(job, position=jobs.queue_position(db, job))


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    """Used when a try-on started early (while the customer browsed fabrics) is no longer wanted."""
    job = _own_job(job_id, session, db)
    jobs.cancel(db, job)
    return job_dict(job)


class SaveBody(BaseModel):
    saved: bool = True


@router.post("/jobs/{job_id}/save")
def save_job(job_id: str, body: SaveBody, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    job = _own_job(job_id, session, db)
    if job.status != "succeeded":
        raise HTTPException(409, "Only finished looks can be saved.")
    job.saved = body.saved
    db.commit()
    return job_dict(job)


@router.get("/jobs/{job_id}/result")
def job_result(job_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    job = _own_job(job_id, session, db)
    if not job.result_path:
        raise HTTPException(404, "No result yet")
    p = private_path(job.result_path)
    return FileResponse(p, media_type=media_type(p), headers={"Cache-Control": "no-store"})


@router.get("/jobs/{job_id}/garment-input")
def job_garment_input(job_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    """The exact garment image that was sent to the model (after fabric transfer) – shown for transparency."""
    job = _own_job(job_id, session, db)
    if not job.garment_input_path:
        raise HTTPException(404, "Not prepared yet")
    p = private_path(job.garment_input_path)
    return FileResponse(p, media_type=media_type(p), headers={"Cache-Control": "no-store"})
