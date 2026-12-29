"""First-run seeding: default store, the standard category list, and SAMPLE garments/fabrics (flagged is_sample)."""
from __future__ import annotations

from sqlalchemy import select

from .db import SessionLocal
from .imaging import dominant_hex
from .models import Category, Fabric, Garment, GarmentVariant, Store
from .sample_assets import garment_image, swatch
from .storage import save_catalog_image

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

# (category slug, name, shape, weave, description, price, details, variants[(name, hex)], fabric kinds)
GARMENTS = [
    ("t-shirts", "Essential Crew Tee", "tee", "jersey", "Soft cotton-jersey crew neck with a relaxed, everyday fit.", "999",
     {"Fit": "Regular", "Material": "100% cotton jersey"}, [("White", "#f2f0ec"), ("Black", "#1d1d1f"), ("Navy", "#1f2d4d")], ["linen", "gingham", "floral"]),
    ("shirts", "Oxford Button-Down", "shirt", "oxford", "Classic oxford-weave shirt with a button-down collar.", "2,499",
     {"Fit": "Tailored", "Material": "Oxford cotton"}, [("White", "#f4f3ef"), ("Sky Blue", "#a9c4e2")], ["linen", "gingham", "tartan", "floral"]),
    ("trousers", "Tailored Chinos", "trousers", "oxford", "Flat-front chinos with a clean tapered leg.", "2,199",
     {"Fit": "Slim taper", "Material": "Stretch cotton twill"}, [("Khaki", "#b9a27a"), ("Navy", "#26324f")], ["linen", "tartan"]),
    ("jeans", "Straight Jeans", "jeans", "denim", "Five-pocket straight-leg jeans.", "2,799",
     {"Fit": "Straight", "Material": "Denim"}, [("Indigo", "#2c3f66"), ("Light Wash", "#7f9cc2")], ["denim"]),
    ("blazers", "Single-Breasted Blazer", "blazer", "oxford", "Two-button blazer with notch lapels.", "6,999",
     {"Fit": "Tailored", "Material": "Wool blend"}, [("Charcoal", "#3b3d42"), ("Camel", "#b08a5a")], ["tartan", "linen"]),
    ("kurtas", "Straight Kurta", "kurta", "jersey", "Straight-cut kurta with a mandarin collar and side slits.", "1,899",
     {"Fit": "Straight", "Material": "Cotton"}, [("Ivory", "#efe8d8"), ("Maroon", "#6e1f2b")], ["linen", "floral", "brocade"]),
    ("dresses", "A-Line Midi Dress", "dress", "jersey", "Fitted bodice with a flowing A-line midi skirt.", "3,499",
     {"Fit": "A-line", "Material": "Viscose crepe"}, [("Emerald", "#1f6b52"), ("Blush", "#e3b6b0")], ["floral", "gingham"]),
]


def seed(sample_data: bool = True) -> None:
    with SessionLocal() as db:
        if db.scalar(select(Store)) is not None:
            return
        store = Store(slug="default", name="Maison Mirror", tagline="AI virtual trial room",
                      welcome_title="See it on you. Instantly.",
                      welcome_subtitle="Take one photo, choose a garment and fabric, and our AI shows you wearing it.")
        db.add(store)
        db.flush()
        cats = {}
        for i, (slug, name, cls) in enumerate(CATEGORIES):
            c = Category(store_id=store.id, slug=slug, name=name, tryon_class=cls, sort_order=i)
            db.add(c)
            cats[slug] = c
        db.flush()
        if sample_data:
            fabrics = {}
            for i, (name, kind, material, key, tile) in enumerate(FABRICS):
                img = swatch(key, seed=i)
                f = Fabric(store_id=store.id, name=name, kind=kind, material=material, tile_scale=tile, is_sample=True,
                           description="Sample swatch (procedurally generated). Replace with a photo of your real fabric.",
                           image_path=save_catalog_image(img, "fabrics"), dominant_hex=dominant_hex(img))
                db.add(f)
                fabrics[key] = f
            for gi, (cat, name, shape, weave, desc, price, details, variants, fab_keys) in enumerate(GARMENTS):
                g = Garment(store_id=store.id, category_id=cats[cat].id, name=name, description=desc, price=price,
                            details=details, sort_order=gi, is_sample=True, collection="Sample collection")
                g.fabrics = [fabrics[k] for k in fab_keys]
                db.add(g)
                db.flush()
                for vi, (vname, hexc) in enumerate(variants):
                    img = garment_image(shape, hexc, seed=gi * 10 + vi, weave=weave)
                    db.add(GarmentVariant(garment_id=g.id, name=vname, color_hex=hexc, sort_order=vi,
                                          image_path=save_catalog_image(img, "garments"), image_width=img.width, image_height=img.height))
        db.commit()
