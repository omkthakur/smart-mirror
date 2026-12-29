"""Tests for the AI worker's body-preserving step (ai_worker/preserve.py: pure numpy/OpenCV, no GPU needed)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai_worker"))
import preserve  # noqa: E402

W, H = 384, 512


def _parse() -> Image.Image:
    """Fake human parse: main person (torso 4, arms 14/15, head 11, pants 6) plus a small second person."""
    a = np.zeros((H, W), np.uint8)
    a[40:100, 160:224] = 11          # head
    a[100:300, 130:254] = 4          # upper clothes
    a[100:290, 100:130] = 14         # left arm
    a[100:290, 254:284] = 15         # right arm
    a[300:500, 140:244] = 6          # pants
    a[420:500, 330:370] = 4          # someone in the background
    return Image.fromarray(a, "P")


def test_mask_is_clamped_to_main_person_silhouette():
    wide = Image.new("L", (W, H), 0)
    wide.paste(255, (40, 90, 344, 510))  # Leffa-style generous repaint box
    out = np.array(preserve.tighten_mask(wide, _parse(), "upper_body")) > 127
    margin = int(W * preserve.MARGIN) + 2
    assert out[200, 192]                       # torso still repainted
    assert not out[200, 100 - margin - 1]      # far outside the left arm: not repainted
    assert not out[460, 350]                   # the background person is never repainted


def test_dresses_may_flare_below_the_hips_only():
    wide = Image.new("L", (W, H), 0)
    wide.paste(255, (40, 90, 344, 510))
    out = np.array(preserve.tighten_mask(wide, _parse(), "dresses")) > 127
    x = 140 - int(W * 0.04)                    # beside the hips, inside the flare band
    assert out[400, x]                         # below the hip line: allowed to flare
    assert not out[200, 100 - int(W * preserve.MARGIN) - 3]  # above it: still clamped
    assert not out[460, 350]                   # background person still excluded


def test_composite_restores_everything_outside_the_mask():
    orig = Image.new("RGB", (W, H), (10, 20, 30))
    gen = Image.new("RGB", (W, H), (200, 100, 50))
    mask = Image.new("L", (W, H), 0)
    mask.paste(255, (100, 100, 200, 300))
    out = np.array(preserve.composite(orig, gen, mask))
    assert tuple(out[200, 150]) == (200, 100, 50)   # inside: generated
    assert tuple(out[20, 20]) == (10, 20, 30)       # outside: exact original pixels
    assert tuple(out[450, 300]) == (10, 20, 30)


def test_old_clothes_are_always_repainted():
    """Where Leffa's mask falls short of the customer's current top (e.g. the shoulders), the top is still repainted,
    so the old garment is never pasted back over the new one. Other people's clothes are not."""
    short = Image.new("L", (W, H), 0)
    short.paste(255, (130, 160, 254, 300))  # misses the top of the shirt (rows 100-160)
    for cat in ("upper_body", "dresses"):
        out = np.array(preserve.tighten_mask(short, _parse(), cat)) > 127
        assert out[110, 190]                    # shoulder area of the old top: repainted
        assert not out[60, 190]                 # head: untouched
        assert not out[460, 350]                # background person's top: untouched
    out = np.array(preserve.tighten_mask(short, _parse(), "dresses")) > 127
    assert not out[450, 190]                    # trousers are not forced into a dress repaint
