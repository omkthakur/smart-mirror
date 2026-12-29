"""Store administration API (bearer-token protected)."""
from __future__ import annotations

import re
import shutil

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import jobs
from ..ai.registry import active_name, statuses
from ..config import Settings, get_settings
from ..db import get_db
from ..imaging import ImageValidationError, dominant_hex, limit_size, load_image, to_jpeg_bytes
from ..models import TRYON_CLASSES, Category, EventLog, Fabric, Garment, GarmentVariant, KioskSession, Store, TryOnJob, as_utc
from ..security import check_admin_password, issue_admin_token, require_admin
from ..serializers import category_dict, fabric_dict, garment_dict, store_dict
from ..storage import delete_catalog_file, save_catalog_image
from .kiosk import current_store

router = APIRouter(prefix="/api/admin", tags=["admin"])
auth = [Depends(require_admin)]
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class LoginBody(BaseModel):
    password: str


@router.post("/login")
def login(body: LoginBody, settings: Settings = Depends(get_settings)):
    if not settings.admin_password:
        raise HTTPException(503, "Admin access is disabled: set SM_ADMIN_PASSWORD in backend/.env and restart the backend.")
    if not check_admin_password(body.password, settings):
        jobs.log_event("warn", "admin", "Failed admin login attempt")
        raise HTTPException(401, "Incorrect password")
    token, exp = issue_admin_token(settings)
    return {"token": token, "expires": exp}


async def _read_image(file: UploadFile, settings: Settings, min_size=(200, 200)):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        return load_image(data, max_bytes=settings.max_upload_mb * 1024 * 1024, min_size=min_size).image
    except ImageValidationError as e:
        raise HTTPException(422, str(e)) from e


# ---------------------------------------------------------------- store / kiosk settings


class StoreBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    tagline: str = Field(default="", max_length=200)
    welcome_title: str = Field(default="", max_length=160)
    welcome_subtitle: str = Field(default="", max_length=300)
    accent_color: str = "#C8A96A"
    idle_timeout_seconds: int = Field(default=120, ge=30, le=1800)
    show_prices: bool = True
    currency: str = Field(default="₹", max_length=8)


@router.get("/store", dependencies=auth)
def get_store(db: Session = Depends(get_db)):
    return store_dict(current_store(db))


@router.put("/store", dependencies=auth)
def update_store(body: StoreBody, db: Session = Depends(get_db)):
    if not HEX.match(body.accent_color):
        raise HTTPException(422, "Accent colour must be #RRGGBB")
    s = current_store(db)
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return store_dict(s)


@router.post("/store/logo", dependencies=auth)
async def upload_logo(file: UploadFile = File(...), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    img = await _read_image(file, settings, (32, 32))
    s = current_store(db)
    delete_catalog_file(s.logo_path)
    s.logo_path = save_catalog_image(limit_size(img, 800), "branding", png=True)
    db.commit()
    return store_dict(s)


# ---------------------------------------------------------------- categories


class CategoryBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    slug: str | None = None
    tryon_class: str = "upper_body"
    description: str = ""
    sort_order: int = 0
    active: bool = True


def _slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "item"


@router.get("/categories", dependencies=auth)
def list_categories(db: Session = Depends(get_db)):
    store = current_store(db)
    counts = dict(db.execute(select(Garment.category_id, func.count()).group_by(Garment.category_id)).all())
    cats = db.scalars(select(Category).where(Category.store_id == store.id).order_by(Category.sort_order, Category.name))
    return [category_dict(c, counts.get(c.id, 0)) for c in cats]


@router.post("/categories", dependencies=auth, status_code=201)
def create_category(body: CategoryBody, db: Session = Depends(get_db)):
    if body.tryon_class not in TRYON_CLASSES:
        raise HTTPException(422, f"tryon_class must be one of {TRYON_CLASSES}")
    store = current_store(db)
    slug = _slugify(body.slug or body.name)
    if db.scalar(select(Category).where(Category.store_id == store.id, Category.slug == slug)):
        raise HTTPException(409, "A category with that name already exists")
    c = Category(store_id=store.id, **(body.model_dump() | {"slug": slug}))
    db.add(c)
    db.commit()
    return category_dict(c, 0)


@router.put("/categories/{cid}", dependencies=auth)
def update_category(cid: int, body: CategoryBody, db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if c is None:
        raise HTTPException(404, "Not found")
    if body.tryon_class not in TRYON_CLASSES:
        raise HTTPException(422, f"tryon_class must be one of {TRYON_CLASSES}")
    data = body.model_dump()
    data["slug"] = _slugify(body.slug or c.slug)
    for k, v in data.items():
        setattr(c, k, v)
    db.commit()
    return category_dict(c)


@router.delete("/categories/{cid}", dependencies=auth, status_code=204)
def delete_category(cid: int, db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if c is None:
        raise HTTPException(404, "Not found")
    for g in c.garments:
        for v in g.variants:
            delete_catalog_file(v.image_path)
    db.delete(c)
    db.commit()


# ---------------------------------------------------------------- garments


class GarmentBody(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    sku: str = ""
    price: str = ""
    collection: str = ""
    details: dict[str, str] = {}
    sort_order: int = 0
    active: bool = True
    fabric_ids: list[int] = []


def _load_garment(db: Session, gid: int) -> Garment:
    g = db.scalar(select(Garment).where(Garment.id == gid).options(selectinload(Garment.variants), selectinload(Garment.fabrics)))
    if g is None:
        raise HTTPException(404, "Garment not found")
    return g


def _apply_garment(g: Garment, body: GarmentBody, db: Session) -> None:
    if db.get(Category, body.category_id) is None:
        raise HTTPException(422, "Unknown category")
    data = body.model_dump(exclude={"fabric_ids"})
    for k, v in data.items():
        setattr(g, k, v)
    fabrics = [db.get(Fabric, fid) for fid in body.fabric_ids]
    if any(f is None for f in fabrics):
        raise HTTPException(422, "Unknown fabric id")
    g.fabrics = fabrics  # type: ignore[assignment]


@router.get("/garments", dependencies=auth)
def list_garments(db: Session = Depends(get_db)):
    store = current_store(db)
    gs = db.scalars(select(Garment).where(Garment.store_id == store.id)
                    .options(selectinload(Garment.variants), selectinload(Garment.fabrics)).order_by(Garment.category_id, Garment.sort_order, Garment.name))
    return [garment_dict(g) for g in gs]


@router.post("/garments", dependencies=auth, status_code=201)
def create_garment(body: GarmentBody, db: Session = Depends(get_db)):
    store = current_store(db)
    g = Garment(store_id=store.id, category_id=body.category_id, name=body.name)
    _apply_garment(g, body, db)
    db.add(g)
    db.commit()
    return garment_dict(_load_garment(db, g.id))


@router.put("/garments/{gid}", dependencies=auth)
def update_garment(gid: int, body: GarmentBody, db: Session = Depends(get_db)):
    g = _load_garment(db, gid)
    _apply_garment(g, body, db)
    db.commit()
    return garment_dict(_load_garment(db, gid))


@router.delete("/garments/{gid}", dependencies=auth, status_code=204)
def delete_garment(gid: int, db: Session = Depends(get_db)):
    g = _load_garment(db, gid)
    for v in g.variants:
        delete_catalog_file(v.image_path)
    db.delete(g)
    db.commit()


@router.post("/garments/{gid}/variants", dependencies=auth, status_code=201)
async def add_variant(gid: int, name: str = Form(...), color_hex: str = Form("#888888"), sort_order: int = Form(0),
                      file: UploadFile = File(...), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    g = _load_garment(db, gid)
    if not HEX.match(color_hex):
        raise HTTPException(422, "Colour must be #RRGGBB")
    img = limit_size(await _read_image(file, settings, (256, 256)), 2048)
    rel = save_catalog_image(img, "garments")
    v = GarmentVariant(garment_id=g.id, name=name.strip()[:80], color_hex=color_hex, image_path=rel,
                       image_width=img.width, image_height=img.height, sort_order=sort_order)
    db.add(v)
    db.commit()
    return garment_dict(_load_garment(db, gid))


@router.delete("/variants/{vid}", dependencies=auth, status_code=204)
def delete_variant(vid: int, db: Session = Depends(get_db)):
    v = db.get(GarmentVariant, vid)
    if v is None:
        raise HTTPException(404, "Not found")
    delete_catalog_file(v.image_path)
    db.delete(v)
    db.commit()


# ---------------------------------------------------------------- fabrics


@router.get("/fabrics", dependencies=auth)
def list_fabrics(db: Session = Depends(get_db)):
    store = current_store(db)
    return [fabric_dict(f) for f in db.scalars(select(Fabric).where(Fabric.store_id == store.id).order_by(Fabric.name))]


@router.post("/fabrics", dependencies=auth, status_code=201)
async def create_fabric(name: str = Form(...), kind: str = Form("fabric"), material: str = Form(""), description: str = Form(""),
                        tile_scale: float = Form(0.25), file: UploadFile = File(...),
                        db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    if kind not in ("fabric", "pattern"):
        raise HTTPException(422, "kind must be fabric or pattern")
    if not 0.03 <= tile_scale <= 1.5:
        raise HTTPException(422, "tile_scale must be between 0.03 and 1.5")
    img = limit_size(await _read_image(file, settings, (128, 128)), 1600)
    store = current_store(db)
    f = Fabric(store_id=store.id, name=name.strip()[:120], kind=kind, material=material[:80], description=description[:300],
               tile_scale=tile_scale, image_path=save_catalog_image(img, "fabrics"), dominant_hex=dominant_hex(img))
    db.add(f)
    db.commit()
    return fabric_dict(f)


class FabricBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = "fabric"
    material: str = ""
    description: str = ""
    tile_scale: float = Field(default=0.25, ge=0.03, le=1.5)
    active: bool = True


@router.put("/fabrics/{fid}", dependencies=auth)
def update_fabric(fid: int, body: FabricBody, db: Session = Depends(get_db)):
    f = db.get(Fabric, fid)
    if f is None:
        raise HTTPException(404, "Not found")
    if body.kind not in ("fabric", "pattern"):
        raise HTTPException(422, "kind must be fabric or pattern")
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    db.commit()
    return fabric_dict(f)


@router.delete("/fabrics/{fid}", dependencies=auth, status_code=204)
def delete_fabric(fid: int, db: Session = Depends(get_db)):
    f = db.get(Fabric, fid)
    if f is None:
        raise HTTPException(404, "Not found")
    delete_catalog_file(f.image_path)
    db.delete(f)
    db.commit()


@router.get("/fabric-preview", dependencies=auth)
def fabric_preview(variant_id: int, fabric_id: int, db: Session = Depends(get_db)):
    """Exactly the garment image the model would receive for this variant + fabric."""
    v, f = db.get(GarmentVariant, variant_id), db.get(Fabric, fabric_id)
    if v is None or f is None:
        raise HTTPException(404, "Not found")
    img = jobs.prepare_garment_image(v, f)
    return Response(to_jpeg_bytes(limit_size(img, 900), 88), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- system


@router.get("/system", dependencies=auth)
def system(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    counts = dict(db.execute(select(TryOnJob.status, func.count()).group_by(TryOnJob.status)).all())
    usage = shutil.disk_usage(settings.data_dir)
    return {
        "active_provider": active_name(),
        "providers": [s.__dict__ for s in statuses()],
        "jobs": counts,
        "typical_seconds": jobs.typical_seconds(db, None),
        "active_sessions": db.scalar(select(func.count()).select_from(KioskSession).where(KioskSession.ended_at.is_(None))) or 0,
        "disk_free_gb": round(usage.free / 1e9, 1),
        "settings": {"session_ttl_minutes": settings.session_ttl_minutes, "share_ttl_hours": settings.share_ttl_hours,
                     "public_base_url": settings.public_base_url or "(auto: LAN address)", "database": settings.database_url.split("://")[0]},
    }


@router.get("/jobs", dependencies=auth)
def recent_jobs(limit: int = 50, db: Session = Depends(get_db)):
    js = db.scalars(select(TryOnJob).order_by(TryOnJob.created_at.desc()).limit(min(limit, 200)))
    return [{"id": j.id, "status": j.status, "garment_name": j.garment_name, "provider": j.provider, "error": j.error,
             "attempts": j.attempts, "created_at": as_utc(j.created_at).isoformat(),
             "total_seconds": (j.result_meta or {}).get("total_seconds")} for j in js]


@router.get("/events", dependencies=auth)
def events(limit: int = 100, db: Session = Depends(get_db)):
    es = db.scalars(select(EventLog).order_by(EventLog.id.desc()).limit(min(limit, 500)))
    return [{"id": e.id, "level": e.level, "source": e.source, "message": e.message, "created_at": as_utc(e.created_at).isoformat()} for e in es]


@router.post("/purge", dependencies=auth)
def purge():
    return {"purged_sessions": jobs.purge_expired()}
