from __future__ import annotations

import time

import numpy as np
from PIL import Image, ImageDraw

from app.imaging import apply_fabric, assess_person_photo, dominant_hex, garment_mask
from app.sample_assets import garment_image, swatch


def test_mask_on_plain_background():
    img = Image.new("RGB", (600, 800), (245, 245, 245))
    ImageDraw.Draw(img).rectangle((150, 150, 450, 650), fill=(30, 50, 120))
    m = garment_mask(img)
    assert m[400, 300] == 255 and m[20, 20] == 0
    assert 0.25 < m.mean() / 255 < 0.4


def test_mask_uniform_image_is_fast_and_bounded():
    t = time.perf_counter()
    m = garment_mask(Image.new("RGB", (1200, 1600), (240, 240, 240)))
    assert time.perf_counter() - t < 3
    assert m.shape == (1600, 1200) and 0 < m.mean() < 255


def test_mask_low_contrast_uses_grabcut_quickly():
    rng = np.random.default_rng(0)
    arr = (rng.normal(128, 30, (1024, 768, 3))).clip(0, 255).astype(np.uint8)  # busy, non-separable background
    t = time.perf_counter()
    m = garment_mask(Image.fromarray(arr))
    assert time.perf_counter() - t < 5
    assert m.shape == (1024, 768)


def test_apply_fabric_keeps_silhouette_and_changes_colour():
    garment = garment_image("shirt", "#ebebeb")
    fabric = swatch("tartan")
    out = apply_fabric(garment, fabric, tile_scale=0.25)
    assert out.size == garment.size
    g, o = np.asarray(garment).astype(int), np.asarray(out).astype(int)
    m = garment_mask(garment) > 0
    assert np.abs(g[~m] - o[~m]).mean() < 3  # background untouched
    assert np.abs(g[m] - o[m]).mean() > 20  # garment re-textured
    assert dominant_hex(out).startswith("#")


def test_person_photo_warnings():
    assert any("landscape" in w for w in assess_person_photo(Image.new("RGB", (1000, 600), (128, 128, 128))))
    assert any("dark" in w for w in assess_person_photo(Image.new("RGB", (600, 800), (10, 10, 10))))
