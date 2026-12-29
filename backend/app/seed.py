"""First-run seeding: default store, the standard category list, and SAMPLE garments/fabrics (flagged is_sample)."""
from __future__ import annotations

from sqlalchemy import select

from .db import SessionLocal
from .imaging import dominant_hex
from .models import Category, Fabric, Garment, GarmentVariant, Store
from .catalog_art import render
from .catalog_data import GARMENTS, SAMPLE_COLLECTION
from .sample_assets import swatch
from .storage import delete_catalog_file, save_catalog_image

CATEGORIES = [
    ("shirts", "Shirts", "upper_body"), ("t-shirts", "T-Shirts", "upper_body"), ("trousers", "Trousers", "lower_body"),
    ("jeans", "Jeans", "lower_body"), ("jackets", "Jackets", "upper_body"), ("blazers", "Blazers", "upper_body"),
    ("suits", "Suits", "upper_body"), ("kurtas", "Kurtas", "dresses"), ("sherwanis", "Sherwanis", "dresses"),
    ("dresses", "Dresses", "dresses"), ("sarees", "Sarees", "dresses"), ("kurtis", "Kurtis", "dresses"),
    ("lehengas", "Lehengas", "dresses"), ("ethnic-wear", "Other Ethnic Wear", "dresses"),
]

FABRICS = [
    ("Indigo Denim", "fabric", "Cotton twill", "denim", 0.22),
    ("Natural Linen", "fabric", "Linen", "linen", 0.30),
    ("Highland Tartan", "pattern", "Wool blend", "tartan", 0.35),
    ("Blue Gingham", "pattern", "Cotton poplin", "gingham", 0.18),
    ("Rose Block Print", "pattern", "Cotton cambric", "floral", 0.35),
    ("Royal Brocade", "pattern", "Silk brocade", "brocade", 0.30),
]

def seed(sample_data: bool = True) -> None:
    with SessionLocal() as db:
        store = db.scalar(select(Store))
        if store is not None:
            if sample_data:
                refresh_sample_garments(db, store)
            return
        store = Store(slug="default", name="Maison Mirror", tagline="AI virtual trial room",
                      welcome_title="See it on you. Instantly.",
                      welcome_subtitle="Take one photo, choose a garment and fabric, and our AI shows you wearing it.")
        db.add(store)
        db.flush()
        for i, (slug, name, cls) in enumerate(CATEGORIES):
            db.add(Category(store_id=store.id, slug=slug, name=name, tryon_class=cls, sort_order=i))
        db.flush()
        if sample_data:
            for i, (name, kind, material, key, tile) in enumerate(FABRICS):
                img = swatch(key, seed=i)
                db.add(Fabric(store_id=store.id, name=name, kind=kind, material=material, tile_scale=tile, is_sample=True,
                              description="Sample swatch (procedurally generated). Replace with a photo of your real fabric.",
                              image_path=save_catalog_image(img, "fabrics"), dominant_hex=dominant_hex(img)))
            db.flush()
            _add_sample_garments(db, store)
        db.commit()


def refresh_sample_garments(db, store: Store) -> int:
    """Swap an older SAMPLE garment set for the current one. Store-added garments are never touched, and nothing is
    added if the store has already deleted every sample garment. Returns the number of garments added."""
    samples = db.scalars(select(Garment).where(Garment.store_id == store.id, Garment.is_sample.is_(True))).all()
    if not samples or all(g.collection == SAMPLE_COLLECTION for g in samples):
        return 0
    for g in samples:
        for v in g.variants:
            delete_catalog_file(v.image_path)
        db.delete(g)
    db.flush()
    n = _add_sample_garments(db, store)
    db.commit()
    return n


def _add_sample_garments(db, store: Store) -> int:
    cats = {c.slug: c for c in db.scalars(select(Category).where(Category.store_id == store.id))}
    fabrics = {f.name: f for f in db.scalars(select(Fabric).where(Fabric.store_id == store.id, Fabric.is_sample.is_(True)))}
    by_key = {key: fabrics.get(name) for name, _, _, key, _ in FABRICS}
    n = 0
    for gi, (cat, name, gtype, print_name, desc, price, details, variants, fab_keys) in enumerate(GARMENTS):
        if cat not in cats:
            continue
        g = Garment(store_id=store.id, category_id=cats[cat].id, name=name, description=desc, price=price,
                    details=details, sort_order=gi, is_sample=True, collection=SAMPLE_COLLECTION)
        g.fabrics = [by_key[k] for k in fab_keys if by_key.get(k) is not None]
        db.add(g)
        db.flush()
        for vi, (vname, hexc, pal) in enumerate(variants):
            img = render(gtype, print_name, pal, seed=gi * 10 + vi)
            db.add(GarmentVariant(garment_id=g.id, name=vname, color_hex=hexc, sort_order=vi,
                                  image_path=save_catalog_image(img, "garments"), image_width=img.width, image_height=img.height))
        n += 1
    return n
