"""Procedurally drawn SAMPLE catalogue artwork (flat-lay garment product images and fabric swatches).

These are original illustrations so the kiosk works out of the box without third-party imagery. They are
flagged `is_sample` in the database and in the admin panel; stores should replace them with real product
photographs (front view, plain light background) for best try-on quality.
"""
from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 768, 1024
BG = (244, 242, 238)


def _hex(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _pts(coords: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return [(x * W, y * H) for x, y in coords]


def _mirror(half: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """half = outline of the garment's left half from top-centre to bottom-centre; mirrored to a closed shape."""
    right = [(1 - x, y) for x, y in reversed(half)]
    return half + right


SHAPES: dict[str, list[tuple[float, float]]] = {
    "tee": _mirror([(0.5, 0.14), (0.41, 0.12), (0.33, 0.15), (0.13, 0.25), (0.20, 0.41), (0.29, 0.36), (0.29, 0.86), (0.5, 0.875)]),
    "shirt": _mirror([(0.5, 0.15), (0.42, 0.10), (0.34, 0.13), (0.22, 0.17), (0.08, 0.75), (0.17, 0.77), (0.26, 0.33), (0.27, 0.9), (0.5, 0.92)]),
    "kurta": _mirror([(0.5, 0.11), (0.44, 0.08), (0.36, 0.10), (0.24, 0.14), (0.11, 0.62), (0.20, 0.64), (0.28, 0.30), (0.27, 0.62), (0.23, 0.96), (0.5, 0.965)]),
    "blazer": _mirror([(0.5, 0.40), (0.40, 0.10), (0.33, 0.11), (0.20, 0.15), (0.08, 0.76), (0.17, 0.78), (0.25, 0.34), (0.25, 0.88), (0.5, 0.90)]),
    "trousers": [(0.30, 0.06), (0.70, 0.06), (0.73, 0.30), (0.71, 0.95), (0.55, 0.95), (0.505, 0.36), (0.495, 0.36), (0.45, 0.95), (0.29, 0.95), (0.27, 0.30)],
    "jeans": [(0.31, 0.06), (0.69, 0.06), (0.72, 0.28), (0.68, 0.95), (0.545, 0.95), (0.505, 0.35), (0.495, 0.35), (0.455, 0.95), (0.32, 0.95), (0.28, 0.28)],
    "dress": _mirror([(0.5, 0.13), (0.42, 0.07), (0.37, 0.08), (0.33, 0.14), (0.31, 0.28), (0.33, 0.40), (0.30, 0.47), (0.13, 0.94), (0.5, 0.96)]),
}

DETAIL_LINES: dict[str, list[list[tuple[float, float]]]] = {
    "tee": [[(0.41, 0.12), (0.45, 0.16), (0.5, 0.17), (0.55, 0.16), (0.59, 0.12)]],
    "shirt": [[(0.5, 0.16), (0.5, 0.92)], [(0.42, 0.10), (0.47, 0.19), (0.5, 0.16)], [(0.58, 0.10), (0.53, 0.19), (0.5, 0.16)],
              [(0.26, 0.33), (0.25, 0.70)], [(0.74, 0.33), (0.75, 0.70)]],
    "kurta": [[(0.5, 0.10), (0.5, 0.36)], [(0.44, 0.08), (0.5, 0.11), (0.56, 0.08)], [(0.27, 0.62), (0.31, 0.74)], [(0.73, 0.62), (0.69, 0.74)]],
    "blazer": [[(0.40, 0.10), (0.46, 0.30), (0.5, 0.40)], [(0.60, 0.10), (0.54, 0.30), (0.5, 0.40)], [(0.5, 0.40), (0.5, 0.90)],
               [(0.30, 0.55), (0.42, 0.55)], [(0.58, 0.55), (0.70, 0.55)]],
    "trousers": [[(0.30, 0.10), (0.70, 0.10)], [(0.40, 0.10), (0.38, 0.95)], [(0.60, 0.10), (0.62, 0.95)]],
    "jeans": [[(0.31, 0.10), (0.69, 0.10)], [(0.30, 0.14), (0.40, 0.20)], [(0.70, 0.14), (0.60, 0.20)], [(0.5, 0.10), (0.5, 0.30)]],
    "dress": [[(0.31, 0.28), (0.5, 0.30), (0.69, 0.28)], [(0.40, 0.40), (0.35, 0.94)], [(0.60, 0.40), (0.65, 0.94)]],
}

BUTTONS: dict[str, list[tuple[float, float]]] = {
    "shirt": [(0.5, y) for y in (0.24, 0.36, 0.48, 0.60, 0.72, 0.84)],
    "kurta": [(0.5, y) for y in (0.15, 0.21, 0.27, 0.33)],
    "blazer": [(0.5, 0.58), (0.5, 0.70)],
}


def _noise(h: int, w: int, rng: np.random.Generator, scale: float) -> np.ndarray:
    n = rng.normal(0, 1, (h // 4 + 1, w // 4 + 1)).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(n, (0, 0), scale)


def garment_image(shape: str, color_hex: str, *, seed: int = 0, weave: str = "jersey") -> Image.Image:
    rng = np.random.default_rng(seed)
    mask_img = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask_img).polygon(_pts(SHAPES[shape]), fill=255)
    mask = np.asarray(mask_img.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
    hard = (np.asarray(mask_img) > 127).astype(np.uint8)
    # soft volume shading from distance to the silhouette edge + broad folds
    dist = cv2.distanceTransform(hard, cv2.DIST_L2, 5)
    vol = np.clip(dist / 40.0, 0, 1) ** 0.6
    folds = _noise(H, W, rng, 18) * 0.07
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.0 - 0.10 * (yy / H) - 0.05 * np.abs(xx / W - 0.45)
    shade = (0.78 + 0.22 * vol + folds) * light
    # fabric micro-texture
    if weave == "denim":
        tw = (np.sin((xx + yy) * 0.9) * 0.5 + 0.5) * 0.10 + _noise(H, W, rng, 0.8) * 0.06
    elif weave == "oxford":
        tw = ((np.sin(xx * 1.4) * np.sin(yy * 1.4)) * 0.5 + 0.5) * 0.06
    else:
        tw = _noise(H, W, rng, 0.7) * 0.035
    base = np.array(_hex(color_hex), np.float32) / 255
    lin = np.power(base, 2.2)[None, None, :] * (shade + tw)[..., None]
    col = np.power(np.clip(lin, 0, 1), 1 / 2.2)
    bg = np.array(BG, np.float32)[None, None, :] / 255
    # faint contact shadow on the backdrop
    sh = cv2.GaussianBlur(hard.astype(np.float32), (0, 0), 14)
    bgimg = bg * (1 - 0.10 * np.roll(np.roll(sh, 8, 0), 6, 1)[..., None])
    out = col * mask[..., None] + bgimg * (1 - mask[..., None])
    img = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    dark = tuple(int(c * 0.72) for c in _hex(color_hex))
    for line in DETAIL_LINES.get(shape, []):
        d.line(_pts(line), fill=dark, width=3, joint="curve")
    for x, y in BUTTONS.get(shape, []):
        r = 7
        d.ellipse([x * W - r, y * H - r, x * W + r, y * H + r], fill=tuple(min(255, int(c * 0.9 + 20)) for c in _hex(color_hex)), outline=dark)
    return img


# ------------------------------------------------------------------ fabric swatches

S = 512


def _canvas(color: str) -> np.ndarray:
    return np.ones((S, S, 3), np.float32) * (np.array(_hex(color), np.float32) / 255)


def swatch(kind: str, seed: int = 0) -> Image.Image:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    if kind == "denim":
        base = _canvas("#2f4a7a")
        tw = np.sin((xx + yy) * 1.1) * 0.5 + 0.5
        img = base * (0.75 + 0.35 * tw[..., None]) + _noise(S, S, rng, 0.6)[..., None] * 0.05
        img += (rng.random((S, S)) > 0.985)[..., None] * 0.25
    elif kind == "linen":
        base = _canvas("#d8cdb6")
        slub = _noise(S, S, rng, 0.5)
        img = base * (0.92 + 0.06 * np.sin(xx * 2.2)[..., None] + 0.06 * np.sin(yy * 2.0)[..., None] + 0.05 * slub[..., None])
    elif kind == "tartan":
        img = _canvas("#7a1420")
        for period, width, col, alpha in ((128, 22, "#0f2a1c", 0.7), (128, 8, "#13213f", 0.6), (64, 3, "#e8c860", 0.55)):
            c = np.array(_hex(col), np.float32) / 255
            bx = ((xx % period) < width).astype(np.float32)
            by = ((yy % period) < width).astype(np.float32)
            for b in (bx, by):
                img = img * (1 - alpha * b[..., None]) + c * alpha * b[..., None]
        img *= (0.94 + 0.06 * (np.sin((xx + yy) * 1.6) * 0.5 + 0.5))[..., None]
    elif kind == "gingham":
        img = _canvas("#f6f6f4")
        blue = np.array(_hex("#3b6fb6"), np.float32) / 255
        bx = ((xx % 48) < 24).astype(np.float32)
        by = ((yy % 48) < 24).astype(np.float32)
        a = 0.45 * bx + 0.45 * by
        img = img * (1 - a[..., None]) + blue * a[..., None]
    elif kind == "floral":
        pil = Image.new("RGB", (S, S), _hex("#efe4cf"))
        d = ImageDraw.Draw(pil)
        for i in range(4):
            for j in range(4):
                cx, cy = i * 128 + 64 + (32 if j % 2 else 0), j * 128 + 64
                for k in range(6):
                    a = k * math.pi / 3
                    px, py = cx + 22 * math.cos(a), cy + 22 * math.sin(a)
                    d.ellipse([px - 16, py - 16, px + 16, py + 16], fill=_hex("#b8324a"))
                d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=_hex("#e9b949"))
                for k in range(2):
                    a = math.pi / 4 + k * math.pi
                    lx, ly = cx + 46 * math.cos(a), cy + 46 * math.sin(a)
                    d.ellipse([lx - 14, ly - 7, lx + 14, ly + 7], fill=_hex("#2f6b45"))
        img = np.asarray(pil).astype(np.float32) / 255
    elif kind == "brocade":
        pil = Image.new("RGB", (S, S), _hex("#5a1630"))
        d = ImageDraw.Draw(pil)
        gold = _hex("#d4a94a")
        for i in range(4):
            for j in range(4):
                cx, cy = i * 128 + 64, j * 128 + 64
                d.polygon([(cx, cy - 34), (cx + 22, cy), (cx, cy + 34), (cx - 22, cy)], outline=gold, width=4)
                d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=gold)
                d.arc([cx - 50, cy - 50, cx + 50, cy + 50], 200, 340, fill=gold, width=3)
        img = np.asarray(pil).astype(np.float32) / 255
        img *= (0.9 + 0.1 * (np.sin(xx * 0.9) * 0.5 + 0.5))[..., None]
    else:
        raise ValueError(kind)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
