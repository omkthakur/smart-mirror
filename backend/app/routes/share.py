"""QR save-to-phone. A share link carries a random 256-bit token (only its HMAC is stored), expires after
SM_SHARE_TTL_HOURS, can be revoked from the kiosk or the phone, and only exposes the selected results."""
from __future__ import annotations

import html
import io
import socket
from datetime import timedelta

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_db
from ..models import KioskSession, ShareLink, Store, TryOnJob, as_utc, utcnow
from ..security import hash_token, new_token
from ..storage import delete_session_files, media_type, private_path
from .kiosk import require_session

router = APIRouter(tags=["share"])


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packet is sent for UDP connect
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def public_base(request: Request, settings: Settings) -> str:
    if settings.public_base_url:
        return settings.public_base_url
    port = request.url.port or 8000
    return f"http://{_lan_ip()}:{port}"


class ShareBody(BaseModel):
    job_ids: list[str] = Field(min_length=1, max_length=12)


@router.post("/api/sessions/me/share", status_code=201)
def create_share(body: ShareBody, request: Request, session: KioskSession = Depends(require_session),
                 db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    jobs = [db.get(TryOnJob, jid) for jid in body.job_ids]
    if any(j is None or j.session_id != session.id or j.status != "succeeded" for j in jobs):
        raise HTTPException(422, "Only your finished looks can be shared.")
    token = new_token()
    expires = utcnow() + timedelta(hours=settings.share_ttl_hours)
    link = ShareLink(token_hash=hash_token(token, settings), session_id=session.id, job_ids=body.job_ids, expires_at=expires)
    db.add(link)
    # keep the photos for as long as the link is valid
    if as_utc(session.expires_at) < expires:
        session.expires_at = expires
    db.commit()
    url = f"{public_base(request, settings)}/s/{token}"
    svg = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    svg.save(buf)
    local_only = url.startswith(("http://127.", "http://localhost"))
    return {"share_id": link.id, "url": url, "qr_svg": buf.getvalue().decode(), "expires_at": expires.isoformat(),
            "warning": "This link uses a local address that phones cannot reach. Set SM_PUBLIC_BASE_URL." if local_only else None}


@router.post("/api/share/{share_id}/revoke", status_code=204)
def revoke_share(share_id: str, session: KioskSession = Depends(require_session), db: Session = Depends(get_db)):
    link = db.get(ShareLink, share_id)
    if link is None or link.session_id != session.id:
        raise HTTPException(404, "Not found")
    link.revoked = True
    db.commit()


def _resolve(token: str, db: Session, settings: Settings) -> ShareLink:
    link = db.scalar(select(ShareLink).where(ShareLink.token_hash == hash_token(token, settings)))
    if link is None or link.revoked or as_utc(link.expires_at) < utcnow():
        raise HTTPException(404, "This link has expired or was removed.")
    return link


_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><meta name="referrer" content="no-referrer"><title>{title}</title>
<style>
body{{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#0d0d0f;color:#f3efe8}}
header{{padding:28px 20px 8px;text-align:center}} h1{{font-size:20px;letter-spacing:.18em;text-transform:uppercase;margin:0;font-weight:500}}
p.sub{{color:#a49e94;font-size:14px;margin:8px 0 0}} main{{padding:12px 16px 40px;max-width:560px;margin:auto}}
figure{{margin:18px 0;background:#18181b;border-radius:18px;overflow:hidden;border:1px solid #2a2a2e}}
img{{width:100%;display:block}} figcaption{{display:flex;justify-content:space-between;align-items:center;padding:12px 14px;font-size:14px;gap:10px}}
a.btn,button{{background:{accent};color:#111;border:0;border-radius:999px;padding:10px 16px;font-weight:600;text-decoration:none;font-size:14px;white-space:nowrap}}
form{{text-align:center;margin-top:28px}} button.ghost{{background:transparent;color:#a49e94;border:1px solid #3a3a3e}}
small{{display:block;text-align:center;color:#77726a;margin-top:18px;line-height:1.5}}
</style></head><body><header><h1>{store}</h1><p class="sub">Your virtual try-on looks</p></header><main>{figures}
<form method="post" action="/s/{token}/delete" onsubmit="return confirm('Delete these photos permanently?')"><button class="ghost" type="submit">Delete my photos now</button></form>
<small>AI-generated images. This private link expires {expires} UTC.<br>Images are deleted automatically when it expires.</small></main></body></html>"""


@router.get("/s/{token}", response_class=HTMLResponse)
def share_page(token: str, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        link = _resolve(token, db, settings)
    except HTTPException:
        return _message_page("This link has expired or was removed.",
                             "Try-on photos are only kept for a limited time. Visit the mirror again to create new looks.", 404)
    link.views += 1
    db.commit()
    store = db.scalar(select(Store).order_by(Store.id))
    figures = []
    for jid in link.job_ids:
        job = db.get(TryOnJob, jid)
        if job is None or not job.result_path:
            continue
        name = html.escape(job.garment_name or "Look")
        figures.append(
            f'<figure><img src="/s/{token}/img/{jid}" alt="{name}"><figcaption><span>{name}</span>'
            f'<a class="btn" href="/s/{token}/img/{jid}?download=1">Download</a></figcaption></figure>'
        )
    body = "".join(figures) or "<p>No images are available any more.</p>"
    return HTMLResponse(
        _PAGE.format(title="Your looks", store=html.escape(store.name if store else "Smart Mirror"), figures=body, token=token,
                     accent=html.escape(store.accent_color if store else "#C8A96A"),
                     expires=as_utc(link.expires_at).strftime("%d %b %Y %H:%M")),
        headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"},
    )


@router.get("/s/{token}/img/{job_id}")
def share_image(token: str, job_id: str, download: int = 0, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    link = _resolve(token, db, settings)
    if job_id not in link.job_ids:
        raise HTTPException(404, "Not found")
    job = db.get(TryOnJob, job_id)
    if job is None or not job.result_path:
        raise HTTPException(404, "Not found")
    p = private_path(job.result_path)
    headers = {"Cache-Control": "private, no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="smart-mirror-look-{job_id[:8]}{p.suffix}"'
    return FileResponse(p, media_type=media_type(p), headers=headers)


@router.post("/s/{token}/delete")
def share_delete(token: str, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Customer-initiated deletion from their phone: revokes all links and erases the session's images."""
    link = _resolve(token, db, settings)
    session = db.get(KioskSession, link.session_id)
    for other in db.scalars(select(ShareLink).where(ShareLink.session_id == link.session_id)):
        other.revoked = True
    if session is not None:
        session.ended_at = utcnow()
        session.photo_path = None
        for j in session.jobs:
            j.result_path = j.garment_input_path = None
    db.commit()
    delete_session_files(link.session_id)
    return RedirectResponse("/share-deleted", status_code=303)


def _message_page(title: str, text: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><html lang='en'><meta charset='utf-8'><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta name='robots' content='noindex'><title>Smart Mirror</title>"
        "<body style='font-family:system-ui;background:#0d0d0f;color:#f3efe8;text-align:center;padding:60px 20px'>"
        f"<h2>{html.escape(title)}</h2><p style='color:#a49e94'>{html.escape(text)}</p></body></html>",
        status_code=status, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"},
    )


@router.get("/share-deleted", response_class=HTMLResponse, include_in_schema=False)
def share_deleted():
    return _message_page("Your photos have been deleted.", "Thank you for visiting.")
