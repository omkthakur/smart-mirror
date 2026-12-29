"""Background processing: a single GPU-friendly worker thread executes try-on jobs in order, and a janitor
thread purges expired sessions / share links. Status is persisted in the database and polled by clients."""
from __future__ import annotations

import logging
import queue
import threading
import time
from datetime import timedelta

from PIL import Image
from sqlalchemy import func, select

from .ai.base import TryOnAdapter, TryOnError, TryOnInput
from .ai.registry import get_adapter
from .db import SessionLocal
from .imaging import apply_fabric, limit_size
from .models import EventLog, Fabric, GarmentVariant, KioskSession, ShareLink, TryOnJob, as_utc, utcnow
from .storage import catalog_path, delete_session_files, private_path, save_private_image

log = logging.getLogger("smart_mirror.jobs")

_queue: queue.Queue[str] = queue.Queue()
_threads: list[threading.Thread] = []
_stop = threading.Event()
_adapter_override: TryOnAdapter | None = None  # tests only

PERSON_MAX_SIDE = 1536
GARMENT_MAX_SIDE = 1536


def set_adapter_override(adapter: TryOnAdapter | None) -> None:
    """Used by the automated test-suite to inject a test double; never set by the application."""
    global _adapter_override
    _adapter_override = adapter


def log_event(level: str, source: str, message: str) -> None:
    with SessionLocal() as db:
        db.add(EventLog(level=level, source=source, message=message[:4000]))
        db.commit()


def enqueue(job_id: str) -> None:
    _queue.put(job_id)


def _update(job_id: str, **fields) -> bool:
    """Write progress to the job. Returns False (and writes nothing) once the customer has cancelled it."""
    with SessionLocal() as db:
        job = db.get(TryOnJob, job_id)
        if job is None or job.status == "cancelled":
            return False
        for k, v in fields.items():
            setattr(job, k, v)
        db.commit()
        return True


def cancel(db, job: TryOnJob) -> None:
    """Cancel a queued or running job. A running generation cannot be interrupted on the GPU, so it finishes and its
    result is discarded instead of being kept (see process())."""
    if job.status in ("queued", "preparing", "generating", "finishing"):
        job.status, job.stage_message, job.finished_at = "cancelled", "Cancelled", utcnow()
        db.commit()


def _discard(rel: str | None) -> None:
    if rel:
        try:
            private_path(rel).unlink(missing_ok=True)
        except OSError:
            log.warning("could not delete discarded file %s", rel)


def prepare_garment_image(variant: GarmentVariant, fabric: Fabric | None) -> Image.Image:
    garment = Image.open(catalog_path(variant.image_path)).convert("RGB")
    garment = limit_size(garment, GARMENT_MAX_SIDE)
    if fabric is not None:
        swatch = Image.open(catalog_path(fabric.image_path)).convert("RGB")
        garment = apply_fabric(garment, swatch, tile_scale=fabric.tile_scale)
    return garment


def process(job_id: str) -> None:
    with SessionLocal() as db:
        job = db.get(TryOnJob, job_id)
        if job is None or job.status not in ("queued",):
            return
        session = db.get(KioskSession, job.session_id) if job.session_id else None
        if session is None or session.ended_at is not None or not session.photo_path:
            job.status, job.error, job.stage_message = "cancelled", "Session ended before processing.", "Cancelled"
            db.commit()
            return
        job.status, job.stage_message = "preparing", "Preparing your photo and the garment"
        job.started_at, job.finished_at, job.error = utcnow(), None, None
        job.attempts += 1
        db.commit()
        variant = db.get(GarmentVariant, job.variant_id) if job.variant_id else None
        fabric = db.get(Fabric, job.fabric_id) if job.fabric_id else None
        photo_rel, session_id = session.photo_path, session.id
        tryon_class, description = job.tryon_class, job.garment_name

    started = time.perf_counter()
    try:
        if variant is None:
            raise TryOnError("The selected garment is no longer in the catalogue.", retryable=False)
        adapter = _adapter_override or get_adapter()
        _update(job_id, provider=adapter.name)
        person = limit_size(Image.open(private_path(photo_rel)).convert("RGB"), PERSON_MAX_SIDE)
        if fabric is not None:
            _update(job_id, stage_message=f"Applying fabric “{fabric.name}” to the garment")
        garment = prepare_garment_image(variant, fabric)
        garment_rel = save_private_image(garment, session_id, f"garment_{job_id}", png=True)
        if not _update(job_id, garment_input_path=garment_rel, status="generating", stage_message=f"Generating with {adapter.label}"):
            _discard(garment_rel)
            return

        def progress(msg: str) -> None:
            _update(job_id, stage_message=msg)

        out = adapter.run(TryOnInput(person=person, garment=garment, tryon_class=tryon_class, garment_description=description), progress)
        _update(job_id, status="finishing", stage_message="Saving your result")
        result_rel = save_private_image(out.image, session_id, f"result_{job_id}")
        meta = dict(out.meta)
        meta["total_seconds"] = round(time.perf_counter() - started, 2)
        meta["fabric_applied"] = fabric is not None
        if not _update(job_id, status="succeeded", stage_message="Done", result_path=result_rel, result_meta=meta, finished_at=utcnow()):
            _discard(result_rel)
            _discard(garment_rel)
            log.info("job %s was cancelled while generating; result discarded", job_id)
            return
        log.info("job %s succeeded in %.1fs", job_id, meta["total_seconds"])
    except TryOnError as e:
        _fail(job_id, str(e), retryable=e.retryable)
    except Exception as e:  # noqa: BLE001
        log.exception("job %s crashed", job_id)
        _fail(job_id, f"Unexpected error: {type(e).__name__}: {e}", retryable=True)


def _fail(job_id: str, message: str, *, retryable: bool) -> None:
    if not _update(job_id, status="failed", error=message, stage_message="Failed", finished_at=utcnow(),
            result_meta={"retryable": retryable}):
        return
    log_event("error", "tryon", f"Job {job_id}: {message}")


def queue_position(db, job: TryOnJob) -> int:
    if job.status != "queued":
        return 0
    return db.scalar(select(func.count()).select_from(TryOnJob).where(TryOnJob.status == "queued", TryOnJob.created_at < job.created_at)) or 0


def typical_seconds(db, provider: str | None) -> float | None:
    """Median total time of recent successful jobs – shown to customers as an honest estimate."""
    q = select(TryOnJob.result_meta).where(TryOnJob.status == "succeeded").order_by(TryOnJob.finished_at.desc()).limit(15)
    if provider:
        q = q.where(TryOnJob.provider == provider)
    vals = sorted(m.get("total_seconds") for m in db.scalars(q) if m and m.get("total_seconds"))
    return vals[len(vals) // 2] if vals else None


def purge_expired() -> int:
    now = utcnow()
    purged = 0
    with SessionLocal() as db:
        for s in db.scalars(select(KioskSession)).all():
            if as_utc(s.expires_at) < now or (s.ended_at and as_utc(s.ended_at) < now - timedelta(minutes=1)):
                # Keep sessions that still have a live share link until that link expires.
                live_share = any(
                    not l.revoked and as_utc(l.expires_at) > now
                    for l in db.scalars(select(ShareLink).where(ShareLink.session_id == s.id))
                )
                if live_share:
                    continue
                delete_session_files(s.id)
                for j in db.scalars(select(TryOnJob).where(TryOnJob.session_id == s.id)):
                    # keep the anonymous job record (statistics, admin history); its images are gone
                    j.session_id, j.result_path, j.garment_input_path = None, None, None
                    if j.status in ("queued", "preparing", "generating", "finishing"):
                        j.status, j.stage_message = "cancelled", "Session expired"
                db.flush()
                db.delete(s)
                purged += 1
        for link in db.scalars(select(ShareLink)).all():
            if as_utc(link.expires_at) < now - timedelta(days=1):
                db.delete(link)
        db.commit()
    if purged:
        log_event("info", "janitor", f"Purged {purged} expired customer session(s) and their photos.")
    return purged


def _worker_loop() -> None:
    while not _stop.is_set():
        try:
            job_id = _queue.get(timeout=0.5)
        except queue.Empty:
            continue
        try:
            process(job_id)
        finally:
            _queue.task_done()


def _janitor_loop() -> None:
    while not _stop.wait(60):
        try:
            purge_expired()
        except Exception:  # noqa: BLE001
            log.exception("purge failed")


def start_workers() -> None:
    if _threads:
        return
    _stop.clear()
    with SessionLocal() as db:
        # Jobs interrupted by a restart are re-queued; queued ones resume in order.
        for job in db.scalars(select(TryOnJob).where(TryOnJob.status.in_(("queued", "preparing", "generating", "finishing")))).all():
            job.status, job.stage_message = "queued", "Waiting in queue (resumed after restart)"
        db.commit()
        pending = [j.id for j in db.scalars(select(TryOnJob).where(TryOnJob.status == "queued").order_by(TryOnJob.created_at))]
    for jid in pending:
        enqueue(jid)
    for target, name in ((_worker_loop, "tryon-worker"), (_janitor_loop, "janitor")):
        t = threading.Thread(target=target, name=name, daemon=True)
        t.start()
        _threads.append(t)


def stop_workers() -> None:
    _stop.set()
    for t in _threads:
        t.join(timeout=2)
    _threads.clear()


def wait_idle(timeout: float = 30) -> bool:
    """Block until the queue is drained (tests)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _queue.unfinished_tasks == 0:
            return True
        time.sleep(0.05)
    return False
