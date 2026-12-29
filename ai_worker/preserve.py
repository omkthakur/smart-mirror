"""Keep the customer's real body shape and everything outside the garment.

Leffa repaints a deliberately generous "agnostic" area: the torso box plus thick strokes along both arms (60 px wide
at 384 px) and up to the neck. Everything in that area is redrawn, and on slim people, close-up photos or boxy
garment photos it comes out bulkier than the real body: thicker arms, wider chest. Pixels outside the area also
drift slightly through the VAE (faces, background people).

Two steps fix this:

1. ``tighten_mask`` (before inference): the repaint area is clamped to the customer's own silhouette plus a small
   margin, so the model cannot paint a body wider than the real one. Other people in the photo are excluded. For
   dresses (and kurtas) only the part above the hip line is clamped, so the garment may still flare below the hips.
2. ``composite`` (after inference): generated pixels are used only inside the repaint area (softly feathered); every
   other pixel is copied back exactly from the original photo.

Limitation: inside the repaint area the model still redraws the body (that is how the old garment is removed), so
items there such as bracelets on the forearms can still be lost.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

# margin around the silhouette, as a fraction of the canvas width (768 px -> ~11 px)
MARGIN = 0.015
FLARE = 0.08  # dresses below the hip line (~60 px)
LOWER_LABELS = (5, 6, 12, 13)  # skirt, pants, left leg, right leg: their top edge is taken as the hip line
# the customer's current clothes that the new garment replaces; always repainted in full, or the old garment would
# be pasted back where Leffa's mask falls short of it (e.g. a tee's shoulders under a kurta)
OLD_CLOTHES = {"upper_body": (4, 7), "dresses": (4, 5, 7), "lower_body": (5, 6)}


def _disk(radius: float) -> np.ndarray:
    r = max(1, int(round(radius)))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def main_person(parse: Image.Image, size: tuple[int, int]) -> np.ndarray:
    """Binary mask (H x W, uint8) of the largest person in the photo, holes filled."""
    labels = np.array(parse.resize(size, Image.NEAREST))
    person = (labels != 0).astype(np.uint8)
    n, comp, stats, _ = cv2.connectedComponentsWithStats(person, connectivity=8)
    if n <= 1:
        return person
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    person = (comp == largest).astype(np.uint8)
    return cv2.morphologyEx(person, cv2.MORPH_CLOSE, _disk(size[0] * 0.01))


def tighten_mask(mask: Image.Image, parse: Image.Image, category: str) -> Image.Image:
    """Clamp Leffa's agnostic mask (mode L, white = repaint) to the main person's silhouette plus a margin."""
    size = mask.size
    m = (np.array(mask.convert("L")) > 127).astype(np.uint8)
    person = main_person(parse, size)
    allowed = cv2.dilate(person, _disk(size[0] * MARGIN))
    labels = np.array(parse.resize(size, Image.NEAREST))
    old = np.isin(labels, OLD_CLOTHES.get(category, ())).astype(np.uint8) & person
    if old.any():
        m = m | cv2.dilate(old, _disk(size[0] * 0.006))
    if category == "dresses":
        rows = np.where(np.isin(labels, LOWER_LABELS).any(axis=1))[0]
        if rows.size:
            # below the hips the garment may flare: allow a wide band around the person (other people stay excluded)
            flare = cv2.dilate(person, _disk(size[0] * FLARE))
            allowed[rows[0]:, :] = flare[rows[0]:, :]
    return Image.fromarray(((m & allowed) * 255).astype(np.uint8), "L")


def composite(original: Image.Image, generated: Image.Image, mask: Image.Image) -> Image.Image:
    """Generated pixels inside the repaint mask, the original photo everywhere else (feathered ~3 px)."""
    w = original.width
    m = (np.array(mask.convert("L").resize(original.size, Image.NEAREST)) > 127).astype(np.uint8)
    m = cv2.dilate(m, _disk(w * 0.003)).astype(np.float32)
    a = cv2.GaussianBlur(m, (0, 0), max(1.0, w * 0.003))[..., None]
    o = np.asarray(original.convert("RGB"), dtype=np.float32)
    g = np.asarray(generated.convert("RGB").resize(original.size, Image.BICUBIC), dtype=np.float32)
    return Image.fromarray(np.clip(g * a + o * (1 - a), 0, 255).astype(np.uint8))
