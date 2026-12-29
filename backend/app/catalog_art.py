"""Procedurally drawn SAMPLE garment product images: flat-lay, front view, plain light backdrop.

Each garment is built from parts (body, sleeves, collar, cuffs, bands...) that are filled with a print, shaded for
volume and folds, and finished with seams, top-stitching and buttons. Prints are drawn from scratch (florals, paisley,
block print, ikat, bandhani, chikankari, brocade, stripes, checks, dots...), so the artwork is original and free to
use. Stores should still replace these with real product photographs for the best try-on results.

    render(garment_type, print_name, palette, seed) -> PIL.Image (768 x 1024)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image

W, H = 768, 1024
SS = 2  # supersampling for anti-aliased part masks
BG = np.array((244, 242, 238), np.float32) / 255

Pt = tuple[float, float]


# ----------------------------------------------------------------------------------------------- colour helpers

def rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def bgr255(c: np.ndarray) -> tuple[int, int, int]:
    c = np.clip(c, 0, 1) * 255
    return int(c[2]), int(c[1]), int(c[0])


def mix(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    return a * (1 - t) + b * t


# ----------------------------------------------------------------------------------------------- geometry helpers

def q(p0: Pt, c: Pt, p1: Pt, n: int = 14) -> list[Pt]:
    """Quadratic Bezier from p0 to p1 (both included)."""
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]))
    return out


def mirror(half: list[Pt]) -> list[Pt]:
    """`half` runs from the top centre down the left side to the bottom centre; returns the closed outline."""
    return half + [(1 - x, y) for x, y in reversed(half)]


def flip(points: list[Pt]) -> list[Pt]:
    return [(1 - x, y) for x, y in points]


# Per-garment proportions: shapes are drawn on a shared template, then widened / shortened about the canvas centre so
# a tee looks like a tee (about 1 : 1.6) rather than a tunic. Set by render() before a garment is built.
_XF = [1.0, 1.0]


def tf(p: Pt) -> Pt:
    return 0.5 + (p[0] - 0.5) * _XF[0], 0.5 + (p[1] - 0.5) * _XF[1]


def poly_mask(points: list[Pt], round_px: float = 2.5) -> np.ndarray:
    """Anti-aliased float mask (H, W) of a polygon in normalised coordinates, corners slightly rounded."""
    m = np.zeros((H * SS, W * SS), np.uint8)
    pts = np.array([[tf(p)[0] * W * SS, tf(p)[1] * H * SS] for p in points], np.int32)
    cv2.fillPoly(m, [pts], 255, lineType=cv2.LINE_AA)
    if round_px > 0:
        m = cv2.GaussianBlur(m, (0, 0), round_px * SS)
        m = np.where(m > 127, 255, 0).astype(np.uint8)
    return cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def rect_mask(x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    return poly_mask([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0)


def px(p: Pt) -> tuple[int, int]:
    x, y = tf(p)
    return int(round(x * W)), int(round(y * H))


# ----------------------------------------------------------------------------------------------- prints

def _noise(rng: np.random.Generator, gh: int, gw: int, blur: float = 0) -> np.ndarray:
    n = cv2.resize(rng.normal(0, 1, (gh, gw)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(n, (0, 0), blur) if blur else n


def _canvas(c: np.ndarray) -> np.ndarray:
    return np.ones((H, W, 3), np.float32) * c


def _grid(cell: float, rng: np.random.Generator, jitter: float = 0.3, half_drop: bool = True):
    rows = int(H / cell) + 2
    cols = int(W / cell) + 2
    for j in range(-1, rows):
        for i in range(-1, cols):
            x = (i + (0.5 if half_drop and j % 2 else 0)) * cell + rng.uniform(-jitter, jitter) * cell
            y = j * cell + rng.uniform(-jitter, jitter) * cell
            yield i, j, x, y


def _draw(img: np.ndarray, fn) -> np.ndarray:
    """Draw with OpenCV on an 8-bit BGR copy, return float RGB."""
    u8 = (np.clip(img, 0, 1)[..., ::-1] * 255).astype(np.uint8).copy()
    fn(u8)
    return u8[..., ::-1].astype(np.float32) / 255


def _ell(u8, c, ax, ang, col, outline=None):
    cv2.ellipse(u8, (int(c[0]), int(c[1])), (max(1, int(ax[0])), max(1, int(ax[1]))), ang, 0, 360, col, -1, cv2.LINE_AA)
    if outline is not None:
        cv2.ellipse(u8, (int(c[0]), int(c[1])), (max(1, int(ax[0])), max(1, int(ax[1]))), ang, 0, 360, outline, 1, cv2.LINE_AA)


def _flower(u8, x, y, r, petals, rot, petal_col, centre_col, edge_col, rng):
    for k in range(petals):
        a = rot + k * 2 * math.pi / petals
        cx, cy = x + r * 0.52 * math.cos(a), y + r * 0.52 * math.sin(a)
        _ell(u8, (cx, cy), (r * 0.5, r * 0.3), math.degrees(a), petal_col, edge_col)
    cv2.circle(u8, (int(x), int(y)), max(2, int(r * 0.2)), centre_col, -1, cv2.LINE_AA)
    for k in range(5):
        a = rng.uniform(0, 2 * math.pi)
        cv2.circle(u8, (int(x + r * 0.12 * math.cos(a)), int(y + r * 0.12 * math.sin(a))), max(1, int(r * 0.04)), edge_col, -1, cv2.LINE_AA)


def _leaf(u8, x, y, length, width, ang, col, vein):
    _ell(u8, (x, y), (length / 2, width / 2), ang, col)
    a = math.radians(ang)
    dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
    cv2.line(u8, (int(x - dx * 0.9), int(y - dy * 0.9)), (int(x + dx * 0.9), int(y + dy * 0.9)), vein, 1, cv2.LINE_AA)


def p_solid(pal, rng):
    return _canvas(rgb(pal["bg"]))


def p_floral(pal, rng, cell=120.0, scale=1.0):
    bg = _canvas(rgb(pal["bg"]))
    cols = [bgr255(rgb(pal[k])) for k in ("c1", "c2") if k in pal]
    centre, leaf = bgr255(rgb(pal.get("c3", "#e9b949"))), bgr255(rgb(pal.get("leaf", "#2f6b45")))
    vein = bgr255(rgb(pal.get("leaf", "#2f6b45")) * 0.7)

    def draw(u8):
        pts = list(_grid(cell * scale, rng, 0.28))
        for _, _, x, y in pts:
            r = rng.uniform(0.26, 0.38) * cell * scale
            for _ in range(2):
                a = rng.uniform(0, 360)
                rad = math.radians(a)
                _leaf(u8, x + r * 1.05 * math.cos(rad), y + r * 1.05 * math.sin(rad), r * 1.3, r * 0.5, a, leaf, vein)
        for _, _, x, y in pts:
            r = rng.uniform(0.26, 0.38) * cell * scale
            pc = cols[int(rng.integers(len(cols)))]
            edge = tuple(int(v * 0.72) for v in pc)
            _flower(u8, x, y, r, int(rng.choice([5, 6])), rng.uniform(0, math.pi), pc, centre, edge, rng)
            bx, by = x + rng.uniform(-0.5, 0.5) * cell * scale, y + rng.uniform(0.35, 0.55) * cell * scale
            cv2.circle(u8, (int(bx), int(by)), max(2, int(r * 0.16)), cols[0], -1, cv2.LINE_AA)
    return _draw(bg, draw)


def p_ditsy(pal, rng):
    return p_floral(pal, rng, cell=120.0, scale=0.42)


def p_tropical(pal, rng):
    bg = _canvas(rgb(pal["bg"]))
    l1, l2 = rgb(pal.get("leaf", "#2f6b45")), rgb(pal.get("leaf2", pal.get("leaf", "#4c8a5a")))
    flower = bgr255(rgb(pal.get("c1", "#e2574c")))

    def draw(u8):
        for _, _, x, y in _grid(170, rng, 0.35):
            ang = rng.uniform(0, 180)
            col = mix(l1, l2, rng.uniform(0, 1))
            length, width = rng.uniform(150, 210), rng.uniform(38, 55)
            a = math.radians(ang)
            # palm-like leaf: central blade plus fronds
            for k in range(-6, 7):
                t = k / 6
                fx, fy = x + math.cos(a) * length / 2 * t, y + math.sin(a) * length / 2 * t
                fl = width * (1 - abs(t) * 0.7)
                for side in (-1, 1):
                    fa = ang + side * 55
                    _ell(u8, (fx + math.cos(math.radians(fa)) * fl * 0.55, fy + math.sin(math.radians(fa)) * fl * 0.55),
                         (fl * 0.6, fl * 0.12), fa, bgr255(col))
            cv2.line(u8, (int(x - math.cos(a) * length / 2), int(y - math.sin(a) * length / 2)),
                     (int(x + math.cos(a) * length / 2), int(y + math.sin(a) * length / 2)), bgr255(col * 0.65), 2, cv2.LINE_AA)
            if rng.random() < 0.45:
                fx, fy = x + rng.uniform(-60, 60), y + rng.uniform(-60, 60)
                _flower(u8, fx, fy, rng.uniform(26, 36), 5, rng.uniform(0, 6), flower, bgr255(rgb(pal.get("c3", "#f2d16b"))),
                        tuple(int(v * 0.7) for v in flower), rng)
    return _draw(bg, draw)


def _teardrop(cx, cy, r, rot):
    """Paisley (boteh) outline: a round base whose top sweeps into a curled tail."""
    pts = []
    for i in range(25):  # round base, through the bottom
        a = math.radians(-15 + 210 * i / 24)
        pts.append((r * math.cos(a), r * math.sin(a)))
    left = pts[-1]
    right = pts[0]
    tip = (r * 0.95, -r * 2.35)
    pts += q(left, (-r * 1.25, -r * 1.7), tip, 14)[1:]
    pts += q(tip, (r * 0.55, -r * 1.2), right, 10)[1:-1]
    c, s = math.cos(rot), math.sin(rot)
    return np.array([(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts], np.int32)


def p_paisley(pal, rng, cell=150.0):
    bg = _canvas(rgb(pal["bg"]))
    c1, c2, c3 = (bgr255(rgb(pal[k])) for k in ("c1", "c2", "c3"))

    def draw(u8):
        for i, j, x, y in _grid(cell, rng, 0.06):
            rot = (0.35 if (i + j) % 2 else -0.35) + rng.uniform(-0.1, 0.1)
            r = cell * 0.22
            cv2.fillPoly(u8, [_teardrop(x, y, r, rot)], c1, cv2.LINE_AA)
            cv2.polylines(u8, [_teardrop(x, y, r * 1.12, rot)], True, c3, 2, cv2.LINE_AA)
            cv2.fillPoly(u8, [_teardrop(x, y, r * 0.62, rot)], c2, cv2.LINE_AA)
            cv2.fillPoly(u8, [_teardrop(x, y, r * 0.3, rot)], c3, cv2.LINE_AA)
            for k in range(0, 40, 3):
                p = _teardrop(x, y, r * 1.32, rot)[k]
                cv2.circle(u8, (int(p[0]), int(p[1])), 2, c2, -1, cv2.LINE_AA)
            # small sprig between motifs
            sx, sy = x + cell * 0.5, y + cell * 0.02
            for k in range(4):
                a = k * math.pi / 2 + 0.4
                _ell(u8, (sx + 7 * math.cos(a), sy + 7 * math.sin(a)), (6, 3), math.degrees(a), c3)
    return _draw(bg, draw)


def p_block(pal, rng, cell=92.0):
    bg = _canvas(rgb(pal["bg"]))
    ink1, ink2 = rgb(pal["c1"]), rgb(pal["c2"])
    layer = np.zeros((H, W), np.uint8)
    layer2 = np.zeros((H, W), np.uint8)
    for i, j, x, y in _grid(cell, rng, 0.0):
        x += rng.uniform(-2, 2)
        y += rng.uniform(-2, 2)
        for k in range(8):
            a = k * math.pi / 4
            _ell(layer, (x + 13 * math.cos(a), y + 13 * math.sin(a)), (11, 5), math.degrees(a), 255)
        cv2.circle(layer2, (int(x), int(y)), 6, 255, -1, cv2.LINE_AA)
        cv2.circle(layer2, (int(x), int(y)), 25, 255, 2, cv2.LINE_AA)
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 4
            cv2.circle(layer2, (int(x + 34 * math.cos(a)), int(y + 34 * math.sin(a))), 3, 255, -1, cv2.LINE_AA)
        # sprig in the gaps
        sx, sy = x + cell / 2, y + cell / 2
        cv2.line(layer, (int(sx - 9), int(sy + 9)), (int(sx + 9), int(sy - 9)), 255, 2, cv2.LINE_AA)
        _ell(layer, (sx - 5, sy - 3), (5, 2.5), -45, 255)
        _ell(layer, (sx + 4, sy + 5), (5, 2.5), -45, 255)
    fade = np.clip(0.78 + 0.22 * _noise(rng, 90, 70, 1.0) + 0.12 * _noise(rng, 512, 384), 0.45, 1)  # hand-printed ink
    a1 = (layer.astype(np.float32) / 255 * fade)[..., None]
    a2 = (layer2.astype(np.float32) / 255 * fade)[..., None]
    img = bg * (1 - a1) + ink1 * a1
    return img * (1 - a2) + ink2 * a2


def p_ikat(pal, rng):
    bg = _canvas(rgb(pal["bg"]))
    c1, c2 = rgb(pal["c1"]), rgb(pal["c2"])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    jitter = np.repeat(rng.normal(0, 7, (H, 1)).astype(np.float32), W, axis=1)  # threads dyed before weaving
    jitter = cv2.GaussianBlur(jitter, (1, 0), sigmaX=0.1, sigmaY=1.5)
    xj = xx + jitter
    ph, pw = 150.0, 130.0
    row = np.floor(yy / ph)
    cx = (np.floor((xj + (row % 2) * pw / 2) / pw) + 0.5) * pw - (row % 2) * pw / 2
    cy = (row + 0.5) * ph
    d = np.abs(xj - cx) / (pw * 0.48) + np.abs(yy - cy) / (ph * 0.46)
    outer = (d < 1).astype(np.float32)
    inner = (d < 0.55).astype(np.float32)
    core = (d < 0.2).astype(np.float32)
    blur = lambda m: cv2.GaussianBlur(m, (0, 0), sigmaX=4, sigmaY=0.6)[..., None]  # noqa: E731
    img = bg * (1 - blur(outer)) + c1 * blur(outer)
    img = img * (1 - blur(inner - core)) + mix(bg, c2, 0.9) * blur(inner - core)
    img = img * (1 - blur(core)) + c1 * blur(core)
    streak = cv2.GaussianBlur(rng.normal(0, 1, (H, 1)).astype(np.float32), (1, 0), sigmaX=0.1, sigmaY=2)
    return img * (0.96 + 0.04 * np.repeat(streak, W, 1))[..., None]


def p_bandhani(pal, rng):
    bg = _canvas(rgb(pal["bg"]))
    dot, centre = bgr255(rgb(pal.get("c1", "#fbf3e4"))), bgr255(rgb(pal.get("c2", "#f2c14e")))

    def draw(u8):
        step = 17
        for y in range(0, H + step, step):
            for x in range(0, W + step, step):
                ox = x + (step / 2 if (y // step) % 2 else 0)
                mx, my = (ox % 136) - 68, (y % 136) - 68
                ring = abs(abs(mx) + abs(my) - 44) < 9
                hub = abs(mx) + abs(my) < 13
                if ring or hub or rng.random() < 0.03:
                    jx, jy = ox + rng.uniform(-2, 2), y + rng.uniform(-2, 2)
                    cv2.circle(u8, (int(jx), int(jy)), 5, dot, -1, cv2.LINE_AA)
                    cv2.circle(u8, (int(jx), int(jy)), 2, centre, -1, cv2.LINE_AA)
    img = _draw(bg, draw)
    return img * (0.93 + 0.07 * _noise(rng, 40, 30, 2))[..., None]  # uneven dye


def p_stripes(pal, rng, kind="breton"):
    bg = _canvas(rgb(pal["bg"]))
    c1 = rgb(pal["c1"])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if kind == "breton":
        m = ((yy % 56) < 17).astype(np.float32)
    elif kind == "pin":
        m = ((xx % 26) < 2.2).astype(np.float32) * 0.85
    elif kind == "candy":
        m = ((xx % 36) < 15).astype(np.float32)
    else:
        raise ValueError(kind)
    m = cv2.GaussianBlur(m, (0, 0), 0.6)[..., None]
    return bg * (1 - m) + c1 * m


def p_check(pal, rng, kind="madras"):
    bg = _canvas(rgb(pal["bg"]))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = bg.copy()
    if kind == "madras":
        bands = [(160, 0, 46, "c1", 0.55), (160, 58, 12, "c2", 0.6), (160, 92, 30, "c3", 0.5), (80, 20, 3, "c4", 0.7)]
    elif kind == "glen":
        bands = [(96, 0, 40, "c1", 0.35), (12, 0, 3, "c1", 0.30), (96, 60, 2, "c2", 0.65)]
    else:
        raise ValueError(kind)
    for period, off, width, key, alpha in bands:
        col = rgb(pal.get(key, pal["c1"]))
        for coord in (xx, yy):
            b = (((coord - off) % period) < width).astype(np.float32)[..., None] * alpha
            img = img * (1 - b) + col * b
    twill = (np.sin((xx + yy) * 1.3) * 0.5 + 0.5)[..., None]
    return img * (0.95 + 0.06 * twill)


def p_polka(pal, rng):
    bg = _canvas(rgb(pal["bg"]))
    c1 = bgr255(rgb(pal["c1"]))

    def draw(u8):
        for _, _, x, y in _grid(52, rng, 0.0):
            cv2.circle(u8, (int(x), int(y)), 9, c1, -1, cv2.LINE_AA)
    return _draw(bg, draw)


def p_geo(pal, rng):
    cols = [rgb(pal[k]) for k in ("bg", "c1", "c2", "c3") if k in pal]
    bg = _canvas(cols[0])
    line = bgr255(rgb(pal.get("line", "#f6efe2")))

    def draw(u8):
        s = 64
        for j in range(-1, H // s + 2):
            for i in range(-1, W // s + 2):
                x0, y0 = i * s + (s / 2 if j % 2 else 0), j * s
                tri = [np.array([(x0, y0), (x0 + s, y0), (x0 + s / 2, y0 + s)], np.int32),
                       np.array([(x0 + s / 2, y0 + s), (x0 + s * 1.5, y0 + s), (x0 + s, y0)], np.int32)]
                for t, k in zip(tri, ((i + j) % len(cols), (i + j + 2) % len(cols))):
                    cv2.fillPoly(u8, [t], bgr255(cols[k]), cv2.LINE_AA)
                    cv2.polylines(u8, [t], True, line, 2, cv2.LINE_AA)
                cv2.circle(u8, (int(x0 + s / 2), int(y0 + s / 3)), 4, line, -1, cv2.LINE_AA)
    return _draw(bg, draw)


def p_chikan(pal, rng):
    base = rgb(pal["bg"])
    bg = _canvas(base)
    thread = bgr255(mix(base, np.ones(3, np.float32), 0.55))
    shadow = bgr255(base * 0.86)

    def draw(u8):
        for col_x in np.arange(40, W, 96):
            prev = None
            for y in range(0, H + 8, 6):
                x = col_x + 18 * math.sin(y / 46 + col_x)
                if prev is not None:
                    cv2.line(u8, (int(prev[0]) + 1, int(prev[1]) + 1), (int(x) + 1, y + 1), shadow, 2, cv2.LINE_AA)
                    cv2.line(u8, (int(prev[0]), int(prev[1])), (int(x), y), thread, 2, cv2.LINE_AA)
                if y % 48 == 0:
                    side = 1 if (y // 48) % 2 else -1
                    for k in range(5):
                        a = k * 2 * math.pi / 5
                        fx, fy = x + side * 20 + 7 * math.cos(a), y + 7 * math.sin(a)
                        _ell(u8, (fx + 1, fy + 1), (5, 3), math.degrees(a), shadow)
                        _ell(u8, (fx, fy), (5, 3), math.degrees(a), thread)
                    _ell(u8, (x - side * 14, y + 10), (8, 3), 40 * side, thread, shadow)
                prev = (x, y)
    return _draw(bg, draw)


def p_brocade(pal, rng):
    bg = _canvas(rgb(pal["bg"]))
    gold = rgb(pal.get("c1", "#d4a94a"))
    layer = np.zeros((H, W), np.uint8)
    for i, j, x, y in _grid(110, rng, 0.0):
        cv2.fillPoly(layer, [_teardrop(x, y, 13, 0.3 if i % 2 else -0.3)], 255, cv2.LINE_AA)
        cv2.polylines(layer, [_teardrop(x, y, 19, 0.3 if i % 2 else -0.3)], True, 255, 2, cv2.LINE_AA)
        sx, sy = x + 55, y + 2
        cv2.polylines(layer, [np.array([(sx, sy - 16), (sx + 10, sy), (sx, sy + 16), (sx - 10, sy)], np.int32)], True, 255, 2, cv2.LINE_AA)
        cv2.circle(layer, (int(sx), int(sy)), 3, 255, -1, cv2.LINE_AA)
    a = (layer.astype(np.float32) / 255)[..., None]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sheen = (0.75 + 0.35 * (np.sin((xx - yy) * 0.05) * 0.5 + 0.5) + 0.1 * _noise(rng, 30, 22, 2))[..., None]
    weave = (0.94 + 0.06 * (np.sin(xx * 1.7) * np.sin(yy * 1.7)))[..., None]
    return (bg * (1 - a) + gold * sheen * a) * weave


def p_denim(pal, rng):
    base = rgb(pal["bg"])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    twill = (np.sin((xx * 0.9 + yy * 0.9)) * 0.5 + 0.5)[..., None]
    slub = _noise(rng, 512, 6, 0.0)[..., None]  # vertical slub lines
    img = base * (0.82 + 0.2 * twill) * (1 + 0.04 * slub)
    flecks = (rng.random((H, W)) > 0.992).astype(np.float32)[..., None]
    return img + flecks * 0.18


PRINTS = {
    "solid": p_solid, "floral": p_floral, "ditsy": p_ditsy, "tropical": p_tropical, "paisley": p_paisley,
    "block": p_block, "ikat": p_ikat, "bandhani": p_bandhani, "polka": p_polka, "geo": p_geo, "chikan": p_chikan,
    "brocade": p_brocade, "denim": p_denim,
    "breton": lambda p, r: p_stripes(p, r, "breton"), "pinstripe": lambda p, r: p_stripes(p, r, "pin"),
    "candy": lambda p, r: p_stripes(p, r, "candy"), "madras": lambda p, r: p_check(p, r, "madras"),
    "glen": lambda p, r: p_check(p, r, "glen"),
}


# ----------------------------------------------------------------------------------------------- garment parts

@dataclass
class Part:
    mask: np.ndarray
    fill: str = "print"           # print | trim | lining | border | rib
    shade: float = 1.0            # overall brightness multiplier (sleeves slightly darker)
    folds: str = "v"              # v (vertical drape) | d (diagonal sleeve) | none
    cast_shadow: bool = True      # darken layers below along this part's edge


@dataclass
class Detail:
    kind: str                     # seam | stitch | button | rivet | zip | gather | crease | rib
    points: list[Pt] = field(default_factory=list)
    size: float = 1.0


@dataclass
class Garment:
    parts: list[Part]
    details: list[Detail]


def _sleeve_pair(left: list[Pt], fill="print", shade=0.95):
    return [Part(poly_mask(left), fill, shade, "d"), Part(poly_mask(flip(left)), fill, shade, "d")]


def _pair(left: list[Pt], **kw):
    return [Part(poly_mask(left), **kw), Part(poly_mask(flip(left)), **kw)]


def _buttons(x: float, ys, size=1.0):
    return [Detail("button", [(x, y)], size) for y in ys]


def tee() -> Garment:
    body = mirror([(0.5, 0.165)] + q((0.5, 0.165), (0.43, 0.16), (0.405, 0.112), 8) +
                  [(0.30, 0.142), (0.287, 0.33), (0.292, 0.87)] + q((0.292, 0.87), (0.4, 0.884), (0.5, 0.884), 6))
    sleeve = [(0.31, 0.14), (0.13, 0.265), (0.205, 0.372), (0.292, 0.33)]
    inner = mirror(q((0.5, 0.128), (0.44, 0.126), (0.405, 0.112), 6) + q((0.405, 0.112), (0.43, 0.16), (0.5, 0.165), 6)[::-1][::-1][:0] +
                   [(0.405, 0.112)] + q((0.405, 0.112), (0.43, 0.16), (0.5, 0.165), 8))
    neck = q((0.405, 0.112), (0.43, 0.16), (0.5, 0.165), 10)
    neck = neck + [(1 - x, y) for x, y in reversed(neck)]
    d = [Detail("rib", neck, 2.2), Detail("stitch", [(0.295, 0.855), (0.5, 0.868), (0.705, 0.855)]),
         Detail("stitch", [(0.142, 0.283), (0.213, 0.355)]), Detail("stitch", [(0.858, 0.283), (0.787, 0.355)]),
         Detail("seam", [(0.31, 0.142), (0.292, 0.33)]), Detail("seam", [(0.69, 0.142), (0.708, 0.33)])]
    return Garment(_sleeve_pair(sleeve) + [Part(poly_mask(inner, 0), "lining", 1, "none", False), Part(poly_mask(body))], d)


def shirt(short: bool = False, camp: bool = False) -> Garment:
    body = mirror([(0.5, 0.172), (0.432, 0.118), (0.315, 0.148), (0.29, 0.345), (0.286, 0.86)] +
                  q((0.286, 0.86), (0.36, 0.935), (0.5, 0.928), 10))
    if short:
        sleeve = [(0.318, 0.146), (0.205, 0.19), (0.158, 0.37), (0.258, 0.392), (0.292, 0.335)]
        cuff_y = None
    else:
        sleeve = [(0.318, 0.146), (0.24, 0.176), (0.172, 0.46), (0.135, 0.735), (0.218, 0.748), (0.24, 0.5), (0.29, 0.345)]
        cuff_y = [(0.135, 0.735), (0.218, 0.748), (0.214, 0.805), (0.13, 0.795)]
    parts = _sleeve_pair(sleeve)
    if cuff_y:
        parts += _pair(cuff_y, fill="print", shade=0.97, folds="none")
    stand = [(0.43, 0.098), (0.57, 0.098), (0.575, 0.125), (0.5, 0.13), (0.425, 0.125)]
    parts += [Part(poly_mask(stand), "lining", 0.9, "none", False), Part(poly_mask(body))]
    tip = (0.395, 0.235) if camp else (0.418, 0.208)
    collar = [(0.452, 0.104), (0.385, 0.122), tip, (0.5, 0.172)]
    parts += _pair(collar, fill="print", shade=1.04, folds="none")
    d = [Detail("seam", [(0.5, 0.172), (0.5, 0.928)]), Detail("stitch", [(0.488, 0.18), (0.488, 0.92)]),
         Detail("seam", [(0.315, 0.148), (0.29, 0.345)]), Detail("seam", [(0.685, 0.148), (0.71, 0.345)]),
         Detail("stitch", [(0.29, 0.845), (0.36, 0.915), (0.5, 0.91), (0.64, 0.915), (0.71, 0.845)])]
    d += _buttons(0.5, [0.21, 0.31, 0.41, 0.51, 0.61, 0.71, 0.81])
    if not camp:
        pocket = [(0.34, 0.29), (0.435, 0.29), (0.435, 0.395), (0.3875, 0.412), (0.34, 0.395), (0.34, 0.29)]
        d += [Detail("seam", pocket), Detail("stitch", [(0.343, 0.305), (0.432, 0.305)])]
    if cuff_y:
        d += [Detail("button", [(0.175, 0.775)], 0.8), Detail("button", [(0.825, 0.775)], 0.8)]
    return Garment(parts, d)


def kurta(kind: str = "kurta") -> Garment:
    """kurta | kurti | anarkali | sherwani"""
    if kind == "kurti":
        body = mirror([(0.5, 0.16)] + q((0.5, 0.16), (0.44, 0.155), (0.42, 0.105), 8) +
                      [(0.33, 0.13), (0.303, 0.3), (0.296, 0.42), (0.215, 0.93)] + q((0.215, 0.93), (0.36, 0.95), (0.5, 0.95), 8))
        sleeve = [(0.335, 0.128), (0.245, 0.16), (0.178, 0.5), (0.252, 0.522), (0.303, 0.3)]
        border = (0.875, 0.96)
    elif kind == "anarkali":
        body = mirror([(0.5, 0.16)] + q((0.5, 0.16), (0.44, 0.155), (0.42, 0.105), 8) +
                      [(0.335, 0.13), (0.31, 0.26), (0.318, 0.36), (0.1, 0.955)] + q((0.1, 0.955), (0.3, 0.985), (0.5, 0.98), 10))
        sleeve = [(0.338, 0.128), (0.26, 0.16), (0.2, 0.62), (0.262, 0.632), (0.312, 0.27)]
        border = (0.9, 0.99)
    else:  # kurta / sherwani
        long = kind == "sherwani"
        hem = 0.955 if long else 0.945
        body = mirror([(0.5, 0.13), (0.44, 0.098), (0.322, 0.128), (0.296, 0.32), (0.292, 0.62), (0.275 if not long else 0.285, hem),
                       (0.5, hem + 0.004)])
        sleeve = [(0.325, 0.126), (0.24, 0.158), (0.165, 0.45), (0.13, 0.66), (0.208, 0.672), (0.232, 0.47), (0.295, 0.32)]
        border = (hem - 0.06, hem + 0.01)
    parts = _sleeve_pair(sleeve)
    if kind in ("kurta", "sherwani"):
        cuff = [(0.13, 0.66), (0.208, 0.672), (0.205, 0.7), (0.127, 0.69)] if kind == "kurta" else None
        if cuff:
            parts += _pair(cuff, fill="border", shade=1, folds="none")
        collar = [(0.44, 0.072), (0.56, 0.072), (0.565, 0.104), (0.5, 0.135), (0.435, 0.104)]
    else:
        collar = None
        inner = mirror([(0.5, 0.118)] + [(0.42, 0.105)] + q((0.42, 0.105), (0.44, 0.155), (0.5, 0.16), 8))
        parts.append(Part(poly_mask(inner, 0), "lining", 1, "none", False))
    body_mask = poly_mask(body)
    parts.append(Part(body_mask))
    parts.append(Part(body_mask * rect_mask(0, border[0], 1, border[1]), "border", 1, "none", False))
    if collar:
        parts.append(Part(poly_mask(collar, 1.5), "border" if kind == "sherwani" else "trim", 1, "none"))
    d: list[Detail] = [Detail("seam", [(0.322, 0.128), (0.296, 0.32)]), Detail("seam", [(0.678, 0.128), (0.704, 0.32)])]
    if kind == "kurta":
        d += [Detail("seam", [(0.5, 0.135), (0.5, 0.36)]), Detail("seam", [(0.29, 0.66), (0.282, 0.885)]),
              Detail("seam", [(0.71, 0.66), (0.718, 0.885)])]
        d += _buttons(0.5, [0.17, 0.23, 0.29, 0.34], 0.7)
    elif kind == "sherwani":
        d += [Detail("seam", [(0.5, 0.135), (0.5, 0.96)])] + _buttons(0.5, [0.16, 0.22, 0.28, 0.34, 0.40, 0.46, 0.52], 0.85)
    elif kind == "kurti":
        neck = q((0.42, 0.105), (0.44, 0.155), (0.5, 0.16), 8)
        d += [Detail("rib", neck + [(1 - x, y) for x, y in reversed(neck)], 2.0), Detail("seam", [(0.5, 0.16), (0.5, 0.235)]),
              Detail("button", [(0.5, 0.245)], 0.6)]
    else:  # anarkali: empire seam and gathers
        d += [Detail("rib", [(0.318, 0.36), (0.5, 0.37), (0.682, 0.36)], 2.4)]
        neck = q((0.42, 0.105), (0.44, 0.155), (0.5, 0.16), 8)
        d += [Detail("rib", neck + [(1 - x, y) for x, y in reversed(neck)], 2.0)]
        for k in range(1, 12):
            t = k / 12
            x0 = 0.318 + (0.682 - 0.318) * t
            x1 = 0.1 + 0.8 * t
            d.append(Detail("gather", [(x0, 0.375), (x1, 0.95)]))
    return Garment(parts, d)


def nehru() -> Garment:
    body = mirror([(0.5, 0.135), (0.44, 0.1), (0.345, 0.118), (0.338, 0.17)] + q((0.338, 0.17), (0.35, 0.33), (0.296, 0.36), 8) +
                  [(0.3, 0.76)] + q((0.3, 0.76), (0.33, 0.8), (0.46, 0.8), 6) + [(0.5, 0.79)])
    collar = [(0.44, 0.074), (0.56, 0.074), (0.565, 0.104), (0.5, 0.138), (0.435, 0.104)]
    d = [Detail("seam", [(0.5, 0.138), (0.5, 0.795)])] + _buttons(0.5, [0.19, 0.29, 0.39, 0.49, 0.59, 0.69], 0.9)
    d += [Detail("seam", [(0.33, 0.57), (0.43, 0.56)]), Detail("seam", [(0.67, 0.57), (0.57, 0.56)]),
          Detail("seam", [(0.37, 0.28), (0.44, 0.27)])]
    return Garment([Part(poly_mask(body)), Part(poly_mask(collar, 1.5), "trim", 1, "none")], d)


def bomber() -> Garment:
    body = mirror([(0.5, 0.125), (0.42, 0.105), (0.305, 0.142), (0.285, 0.34), (0.285, 0.78), (0.5, 0.785)])
    sleeve = [(0.31, 0.14), (0.22, 0.175), (0.15, 0.45), (0.12, 0.69), (0.215, 0.705), (0.245, 0.48), (0.287, 0.34)]
    cuff = [(0.12, 0.69), (0.215, 0.705), (0.21, 0.76), (0.118, 0.748)]
    hem = [(0.285, 0.775), (0.715, 0.775), (0.715, 0.84), (0.285, 0.84)]
    collar = mirror([(0.5, 0.128)] + q((0.5, 0.128), (0.44, 0.122), (0.42, 0.105), 6) + [(0.425, 0.08)] +
                    q((0.425, 0.08), (0.45, 0.1), (0.5, 0.102), 6))
    parts = _sleeve_pair(sleeve) + _pair(cuff, fill="rib", shade=1, folds="none")
    parts += [Part(poly_mask(body)), Part(poly_mask(hem, 1.5), "rib", 1, "none"), Part(poly_mask(collar, 1), "rib", 1, "none")]
    d = [Detail("zip", [(0.5, 0.115), (0.5, 0.835)]), Detail("seam", [(0.305, 0.142), (0.285, 0.34)]),
         Detail("seam", [(0.695, 0.142), (0.715, 0.34)]), Detail("seam", [(0.33, 0.52), (0.36, 0.66)]),
         Detail("seam", [(0.67, 0.52), (0.64, 0.66)])]
    return Garment(parts, d)


def blazer() -> Garment:
    body = mirror([(0.5, 0.14), (0.435, 0.106), (0.31, 0.142), (0.29, 0.345), (0.287, 0.875)] +
                  q((0.287, 0.875), (0.4, 0.885), (0.5, 0.86), 8))
    sleeve = [(0.315, 0.14), (0.235, 0.172), (0.17, 0.46), (0.135, 0.74), (0.218, 0.752), (0.24, 0.5), (0.292, 0.345)]
    vee = [(0.435, 0.106), (0.565, 0.106), (0.5, 0.45)]
    lapel = [(0.438, 0.104), (0.372, 0.16), (0.392, 0.178), (0.362, 0.205), (0.47, 0.45), (0.5, 0.45)]
    parts = _sleeve_pair(sleeve) + [Part(poly_mask(body)), Part(poly_mask(vee, 0), "lining", 0.8, "none", False)]
    parts += _pair(lapel, fill="print", shade=1.05, folds="none")
    d = _buttons(0.5, [0.5, 0.61], 1.15) + [Detail("seam", [(0.5, 0.45), (0.5, 0.86)])]
    for side in (1, -1):
        f = (lambda p: p) if side == 1 else (lambda p: (1 - p[0], p[1]))  # noqa: E731
        d += [Detail("seam", [f((0.33, 0.64)), f((0.45, 0.64)), f((0.45, 0.665)), f((0.33, 0.665)), f((0.33, 0.64))]),
              Detail("seam", [f((0.31, 0.142)), f((0.29, 0.345))]), Detail("seam", [f((0.375, 0.215)), f((0.41, 0.33))])]
        d += [Detail("button", [f((0.165, 0.715 - k * 0.022))], 0.5) for k in range(3)]
    d += [Detail("seam", [(0.6, 0.33), (0.67, 0.325)])]
    return Garment(parts, d)


def dress(kind: str = "flare") -> Garment:
    """flare | wrap | shirt | sun"""
    if kind == "sun":
        body = mirror([(0.5, 0.2), (0.41, 0.2), (0.4, 0.14), (0.388, 0.14), (0.34, 0.24), (0.338, 0.37), (0.17, 0.94)] +
                      q((0.17, 0.94), (0.33, 0.96), (0.5, 0.958), 8))
        parts = [Part(poly_mask(body))]
        straps = [[(0.395, 0.07), (0.408, 0.07), (0.405, 0.145), (0.39, 0.145)]]
        parts += [Part(poly_mask(s, 0.5), "print", 1, "none") for s in straps] + \
                 [Part(poly_mask(flip(s), 0.5), "print", 1, "none") for s in straps]
        d = [Detail("seam", [(0.41, 0.2), (0.59, 0.2)]), Detail("rib", [(0.338, 0.37), (0.5, 0.375), (0.662, 0.37)], 1.6)]
        d += [Detail("gather", [(0.34 + 0.32 * t, 0.38), (0.18 + 0.64 * t, 0.93)]) for t in np.linspace(0.08, 0.92, 9)]
        return Garment(parts, d)
    neck_depth = {"flare": 0.165, "wrap": 0.3, "shirt": 0.17}[kind]
    hem_w = {"flare": 0.15, "wrap": 0.22, "shirt": 0.27}[kind]
    hem_y = {"flare": 0.955, "wrap": 0.93, "shirt": 0.93}[kind]
    body = mirror([(0.5, neck_depth)] + q((0.5, neck_depth), (0.45, neck_depth * 0.75 + 0.03), (0.42, 0.108), 8) +
                  [(0.352, 0.125), (0.332, 0.265), (0.338, 0.38), (hem_w, hem_y)] + q((hem_w, hem_y), (0.33, hem_y + 0.02), (0.5, hem_y + 0.015), 8))
    sleeve = {"flare": [(0.355, 0.123), (0.265, 0.158), (0.238, 0.27), (0.318, 0.284), (0.334, 0.24)],
              "wrap": [(0.355, 0.123), (0.27, 0.158), (0.2, 0.52), (0.27, 0.535), (0.334, 0.27)],
              "shirt": [(0.355, 0.123), (0.265, 0.16), (0.235, 0.29), (0.318, 0.305), (0.334, 0.24)]}[kind]
    parts = _sleeve_pair(sleeve)
    inner = mirror([(0.5, 0.122), (0.42, 0.108)] + q((0.42, 0.108), (0.45, neck_depth * 0.75 + 0.03), (0.5, neck_depth), 8))
    parts += [Part(poly_mask(inner, 0), "lining", 1, "none", False), Part(poly_mask(body))]
    d: list[Detail] = []
    waist = [(0.338, 0.38), (0.5, 0.385), (0.662, 0.38)]
    if kind == "shirt":
        collar = [(0.45, 0.1), (0.385, 0.118), (0.415, 0.2), (0.5, 0.17)]
        parts += _pair(collar, fill="print", shade=1.04, folds="none")
        parts.append(Part(poly_mask([(0.334, 0.372), (0.666, 0.372), (0.666, 0.4), (0.334, 0.4)], 1), "trim", 1, "none"))
        d += [Detail("seam", [(0.5, 0.17), (0.5, 0.94)])] + _buttons(0.5, [0.21, 0.28, 0.35, 0.46, 0.56, 0.66, 0.76, 0.86], 0.75)
    elif kind == "wrap":
        parts.append(Part(poly_mask([(0.334, 0.372), (0.666, 0.372), (0.666, 0.398), (0.334, 0.398)], 1), "print", 1.05, "none"))
        tie = [(0.62, 0.385), (0.66, 0.39), (0.7, 0.52), (0.675, 0.525)]
        parts.append(Part(poly_mask(tie, 1), "print", 1.03, "none"))
        d += [Detail("seam", [(0.5, 0.3), (0.62, 0.385), (0.75, 0.93)])]
    else:
        d += [Detail("rib", waist, 1.6)]
        d += [Detail("gather", [(0.34 + 0.32 * t, 0.395), (0.16 + 0.68 * t, 0.94)]) for t in np.linspace(0.08, 0.92, 9)]
    return Garment(parts, d)


def trousers(kind: str = "tailored") -> Garment:
    """tailored | palazzo | jeans"""
    if kind == "palazzo":
        leg = [(0.31, 0.105), (0.5, 0.105), (0.503, 0.37), (0.485, 0.95), (0.16, 0.95), (0.29, 0.38)]
    elif kind == "jeans":
        leg = [(0.312, 0.1), (0.5, 0.1), (0.505, 0.335), (0.468, 0.95), (0.33, 0.95), (0.29, 0.36)]
    else:
        leg = [(0.305, 0.1), (0.5, 0.1), (0.506, 0.34), (0.48, 0.95), (0.312, 0.95), (0.284, 0.38)]
    band = [(0.305, 0.058), (0.695, 0.058), (0.695, 0.104), (0.305, 0.104)]
    parts = _pair(leg, fill="print", shade=1.0, folds="v")
    parts.append(Part(poly_mask(band, 1), "rib" if kind == "palazzo" else "print", 1.02, "none"))
    d: list[Detail] = [Detail("seam", [(0.5, 0.104), (0.503, 0.335)])]
    if kind == "palazzo":
        d += [Detail("gather", [(x, 0.06), (x, 0.1)]) for x in np.linspace(0.32, 0.68, 18)]
        d += [Detail("gather", [(0.42, 0.4), (0.33, 0.94)]), Detail("gather", [(0.58, 0.4), (0.67, 0.94)])]
        return Garment(parts, d)
    for side in (1, -1):
        f = (lambda p: p) if side == 1 else (lambda p: (1 - p[0], p[1]))  # noqa: E731
        d += [Detail("seam", [f((0.36, 0.104)), f((0.307, 0.2))])]
        d += [Detail("loop", [f((0.36, 0.058)), f((0.36, 0.104))]), Detail("loop", [f((0.45, 0.058)), f((0.45, 0.104))])]
        if kind == "tailored":
            d += [Detail("crease", [f((0.4, 0.11)), f((0.396, 0.94))])]
        else:
            d += [Detail("stitch", [f((0.312, 0.13)), f((0.37, 0.12)), f((0.41, 0.104))])]
            d += [Detail("rivet", [f((0.318, 0.125))]), Detail("stitch", [f((0.34, 0.935)), f((0.465, 0.935))])]
    if kind == "jeans":
        d += [Detail("stitch", [(0.47, 0.11), (0.47, 0.27), (0.5, 0.31)]), Detail("button", [(0.5, 0.08)], 0.9),
              Detail("stitch", [(0.305, 0.096), (0.695, 0.096)]), Detail("stitch", [(0.305, 0.066), (0.695, 0.066)]),
              Detail("seam", [(0.6, 0.13), (0.66, 0.13), (0.66, 0.17), (0.6, 0.17)])]
    else:
        d += [Detail("seam", [(0.47, 0.11), (0.47, 0.27), (0.5, 0.31)]), Detail("button", [(0.5, 0.08)], 0.8)]
    return Garment(parts, d)


BUILDERS = {
    "tee": tee, "shirt": shirt, "shirt_short": lambda: shirt(short=True, camp=True),
    "kurta": kurta, "kurti": lambda: kurta("kurti"), "anarkali": lambda: kurta("anarkali"), "sherwani": lambda: kurta("sherwani"),
    "nehru": nehru, "bomber": bomber, "blazer": blazer,
    "dress_flare": dress, "dress_wrap": lambda: dress("wrap"), "dress_shirt": lambda: dress("shirt"), "dress_sun": lambda: dress("sun"),
    "trousers": trousers, "palazzo": lambda: trousers("palazzo"), "jeans": lambda: trousers("jeans"),
}


PROPORTIONS = {"tee": (1.25, 0.82), "shirt": (1.25, 0.82), "shirt_short": (1.25, 0.82), "bomber": (1.22, 0.85),
               "blazer": (1.22, 0.85), "nehru": (1.25, 0.85), "kurta": (1.12, 0.95), "sherwani": (1.12, 0.95),
               "kurti": (1.1, 0.95)}

# ----------------------------------------------------------------------------------------------- rendering

def _shading(mask: np.ndarray, folds: str, rng: np.random.Generator) -> np.ndarray:
    hard = (mask > 0.5).astype(np.uint8)
    dist = cv2.distanceTransform(hard, cv2.DIST_L2, 5)
    vol = np.clip(dist / 32.0, 0, 1) ** 0.55
    shade = 0.8 + 0.22 * vol
    if folds == "v":
        shade = shade + 0.055 * _noise(rng, 6, 26, 6)
    elif folds == "d":
        n = _noise(rng, 18, 18, 10)
        shade = shade + 0.05 * n
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return shade * (1.03 - 0.08 * yy / H - 0.04 * np.abs(xx / W - 0.42))


def _micro_texture(rng: np.random.Generator) -> np.ndarray:
    return 1 + 0.025 * _noise(rng, 512, 384, 0.6)


def _dashed(u8, pts, col, dash=6, gap=5, thick=1):
    pix = [np.array(px(p), np.float32) for p in pts]
    for a, b in zip(pix, pix[1:]):
        seg = b - a
        length = float(np.hypot(*seg))
        if length < 1:
            continue
        step = seg / length
        t = 0.0
        while t < length:
            p0 = a + step * t
            p1 = a + step * min(t + dash, length)
            cv2.line(u8, tuple(int(v) for v in p0), tuple(int(v) for v in p1), col, thick, cv2.LINE_AA)
            t += dash + gap


def _details(img: np.ndarray, details: list[Detail], pal: dict, garment_alpha: np.ndarray) -> np.ndarray:
    u8 = (np.clip(img, 0, 1)[..., ::-1] * 255).astype(np.uint8).copy()
    local = lambda p: img[min(H - 1, max(0, px(p)[1])), min(W - 1, max(0, px(p)[0]))]  # noqa: E731
    thread = rgb(pal.get("thread", "#000000")) if "thread" in pal else None
    trim = rgb(pal.get("trim", pal.get("c1", pal["bg"])))
    for d in details:
        base = local(d.points[0])
        dark = bgr255(base * 0.62)
        if d.kind == "seam":
            cv2.polylines(u8, [np.array([px(p) for p in d.points], np.int32)], False, dark, 2, cv2.LINE_AA)
            cv2.polylines(u8, [np.array([(x + 1, y + 1) for x, y in (px(p) for p in d.points)], np.int32)], False,
                          bgr255(np.minimum(base * 1.12, 1)), 1, cv2.LINE_AA)
        elif d.kind == "stitch":
            col = bgr255(thread) if thread is not None else bgr255(base * 0.7)
            _dashed(u8, d.points, col, thick=2 if thread is not None else 1)
        elif d.kind == "rib":
            cv2.polylines(u8, [np.array([px(p) for p in d.points], np.int32)], False, bgr255(trim * 0.95), int(6 * d.size), cv2.LINE_AA)
            cv2.polylines(u8, [np.array([px(p) for p in d.points], np.int32)], False, bgr255(trim * 0.7), 1, cv2.LINE_AA)
        elif d.kind == "gather" or d.kind == "crease":
            p0, p1 = px(d.points[0]), px(d.points[1])
            light = d.kind == "crease"
            cv2.line(u8, p0, p1, bgr255(np.minimum(base * (1.12 if light else 0.86), 1)), 2 if light else 3, cv2.LINE_AA)
        elif d.kind == "button":
            x, y = px(d.points[0])
            r = int(8 * d.size)
            bcol = rgb(pal.get("button", "#f1ede4"))
            cv2.circle(u8, (x + 1, y + 2), r, bgr255(base * 0.5), -1, cv2.LINE_AA)
            cv2.circle(u8, (x, y), r, bgr255(bcol), -1, cv2.LINE_AA)
            cv2.circle(u8, (x, y), r, bgr255(bcol * 0.7), 1, cv2.LINE_AA)
            for hx, hy in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
                cv2.circle(u8, (x + hx, y + hy), 1, bgr255(bcol * 0.55), -1, cv2.LINE_AA)
        elif d.kind == "rivet":
            x, y = px(d.points[0])
            cv2.circle(u8, (x, y), 5, bgr255(rgb("#b27a3c")), -1, cv2.LINE_AA)
            cv2.circle(u8, (x - 1, y - 1), 2, bgr255(rgb("#e3b77a")), -1, cv2.LINE_AA)
        elif d.kind == "zip":
            p0, p1 = px(d.points[0]), px(d.points[1])
            cv2.line(u8, p0, p1, bgr255(base * 0.45), 7, cv2.LINE_AA)
            for y in range(p0[1], p1[1], 5):
                cv2.line(u8, (p0[0] - 3, y), (p0[0] + 3, y), bgr255(rgb("#c9c6bd")), 2, cv2.LINE_AA)
            cv2.rectangle(u8, (p0[0] - 6, p0[1] + 4), (p0[0] + 6, p0[1] + 22), bgr255(rgb("#d8d5cc")), -1, cv2.LINE_AA)
        elif d.kind == "loop":
            p0, p1 = px(d.points[0]), px(d.points[1])
            cv2.rectangle(u8, (p0[0] - 4, p0[1]), (p1[0] + 4, p1[1]), bgr255(base * 0.9), -1, cv2.LINE_AA)
            cv2.rectangle(u8, (p0[0] - 4, p0[1]), (p1[0] + 4, p1[1]), dark, 1, cv2.LINE_AA)
    out = u8[..., ::-1].astype(np.float32) / 255
    a = garment_alpha[..., None]
    return out * a + img * (1 - a)  # never draw details onto the backdrop


def render(garment_type: str, print_name: str, pal: dict, seed: int = 0) -> Image.Image:
    rng = np.random.default_rng(seed)
    _XF[:] = PROPORTIONS.get(garment_type, (1.0, 1.0))
    try:
        g = BUILDERS[garment_type]()
    finally:
        _XF[:] = [1.0, 1.0]
    _XF[:] = PROPORTIONS.get(garment_type, (1.0, 1.0))  # details are placed with the same transform
    main = PRINTS[print_name](pal, rng)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if print_name == "denim":
        fade = np.exp(-(((xx - W * 0.4) / (W * 0.06)) ** 2 + ((yy - H * 0.42) / (H * 0.12)) ** 2))
        fade = fade + np.exp(-(((xx - W * 0.6) / (W * 0.06)) ** 2 + ((yy - H * 0.42) / (H * 0.12)) ** 2))
        fade = fade + 0.6 * np.exp(-(((xx - W * 0.4) / (W * 0.05)) ** 2 + ((yy - H * 0.62) / (H * 0.05)) ** 2))
        fade = fade + 0.6 * np.exp(-(((xx - W * 0.6) / (W * 0.05)) ** 2 + ((yy - H * 0.62) / (H * 0.05)) ** 2))
        main = np.clip(main + 0.22 * fade[..., None] * (1 + 0.5 * _noise(rng, 200, 16, 0))[..., None], 0, 1)
    trim = _canvas(rgb(pal.get("trim", pal["bg"])))

    def trim_fill():
        return PRINTS[pal["trim_print"]](pal, np.random.default_rng(seed + 7)) if "trim_print" in pal else trim

    def border_fill():
        return PRINTS[pal.get("border_print", "block")]({"bg": pal.get("border_bg", pal.get("trim", pal["bg"])),
                                                         "c1": pal.get("border_c1", pal.get("c1", "#d4a94a")),
                                                         "c2": pal.get("border_c2", pal.get("c2", "#7a1420")),
                                                         "c3": pal.get("c3", "#e9b949")}, np.random.default_rng(seed + 3))

    fills = {"print": lambda: main, "trim": trim_fill, "border": border_fill,
             "rib": lambda: trim * (0.92 + 0.08 * (np.sin(xx * 0.9) * 0.5 + 0.5))[..., None], "lining": lambda: main * 0.55}

    union = np.zeros((H, W), np.float32)
    for p in g.parts:
        union = np.maximum(union, p.mask)
    # backdrop with a soft contact shadow
    sh = cv2.GaussianBlur(union, (0, 0), 16)
    canvas = _canvas(BG) * (1 - 0.13 * np.roll(np.roll(sh, 10, 0), 6, 1))[..., None]
    texture = _micro_texture(rng)
    garment_alpha = np.zeros((H, W), np.float32)
    lin_cache: dict[str, np.ndarray] = {}
    for p in g.parts:
        ys, xs = np.nonzero(p.mask > 0.002)
        if ys.size == 0:
            continue
        # work only inside the part's bounding box (plus room for its cast shadow)
        y0, y1 = max(0, ys.min() - 16), min(H, ys.max() + 17)
        x0, x1 = max(0, xs.min() - 16), min(W, xs.max() + 17)
        box = (slice(y0, y1), slice(x0, x1))
        m = p.mask[box]
        if p.cast_shadow:
            shadow = cv2.GaussianBlur(m, (0, 0), 5) * (1 - m) * garment_alpha[box]
            canvas[box] *= (1 - 0.32 * shadow)[..., None]
        if p.fill not in lin_cache:
            lin_cache[p.fill] = np.power(np.clip(fills[p.fill](), 0, 1), 2.2)
        shade = _shading(p.mask, p.folds, rng)[box] * p.shade * texture[box]
        col = np.power(np.clip(lin_cache[p.fill][box] * shade[..., None], 0, 1), 1 / 2.2)
        a = m[..., None]
        canvas[box] = canvas[box] * (1 - a) + col * a
        garment_alpha[box] = np.maximum(garment_alpha[box], m)
        # crisp, slightly darker outline so overlapping parts read as separate pieces
        edge = np.clip(m - cv2.erode(m, np.ones((3, 3), np.uint8)), 0, 1)
        canvas[box] *= (1 - 0.25 * edge)[..., None]
    try:
        canvas = _details(canvas, g.details, pal, garment_alpha)
    finally:
        _XF[:] = [1.0, 1.0]
    return Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8))
