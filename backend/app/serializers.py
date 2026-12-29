"""Plain-dict serialisers shared by kiosk and admin routes."""
from __future__ import annotations

from .models import Category, Fabric, Garment, GarmentVariant, Store, TryOnJob, as_utc


def media_url(rel: str | None) -> str | None:
    return f"/media/catalog/{rel}" if rel else None


def store_dict(s: Store) -> dict:
    return {
        "id": s.id, "slug": s.slug, "name": s.name, "tagline": s.tagline,
        "welcome_title": s.welcome_title, "welcome_subtitle": s.welcome_subtitle,
        "accent_color": s.accent_color, "logo_url": media_url(s.logo_path),
        "idle_timeout_seconds": s.idle_timeout_seconds, "show_prices": s.show_prices, "currency": s.currency,
    }


def category_dict(c: Category, garment_count: int | None = None) -> dict:
    d = {"id": c.id, "slug": c.slug, "name": c.name, "tryon_class": c.tryon_class, "description": c.description,
         "sort_order": c.sort_order, "active": c.active}
    if garment_count is not None:
        d["garment_count"] = garment_count
    return d


def variant_dict(v: GarmentVariant) -> dict:
    return {"id": v.id, "name": v.name, "color_hex": v.color_hex, "image_url": media_url(v.image_path),
            "width": v.image_width, "height": v.image_height, "sort_order": v.sort_order}


def fabric_dict(f: Fabric) -> dict:
    return {"id": f.id, "name": f.name, "kind": f.kind, "material": f.material, "description": f.description,
            "image_url": media_url(f.image_path), "dominant_hex": f.dominant_hex, "tile_scale": f.tile_scale,
            "active": f.active, "is_sample": f.is_sample}


def garment_dict(g: Garment) -> dict:
    return {
        "id": g.id, "category_id": g.category_id, "name": g.name, "description": g.description, "sku": g.sku,
        "price": g.price, "collection": g.collection, "details": g.details or {}, "sort_order": g.sort_order,
        "active": g.active, "is_sample": g.is_sample,
        "variants": [variant_dict(v) for v in g.variants],
        "fabric_ids": sorted(f.id for f in g.fabrics),
    }


def job_dict(j: TryOnJob, *, position: int = 0, typical: float | None = None) -> dict:
    return {
        "id": j.id, "status": j.status, "stage_message": j.stage_message, "error": j.error,
        "retryable": bool((j.result_meta or {}).get("retryable", True)) if j.status == "failed" else None,
        "garment_id": j.garment_id, "variant_id": j.variant_id, "fabric_id": j.fabric_id,
        "garment_name": j.garment_name, "provider": j.provider, "attempts": j.attempts, "saved": j.saved,
        "queue_position": position, "typical_seconds": typical,
        "created_at": as_utc(j.created_at).isoformat() if j.created_at else None,
        "started_at": as_utc(j.started_at).isoformat() if j.started_at else None,
        "finished_at": as_utc(j.finished_at).isoformat() if j.finished_at else None,
        "meta": {k: v for k, v in (j.result_meta or {}).items() if k != "retryable"},
        "has_result": bool(j.result_path),
    }
