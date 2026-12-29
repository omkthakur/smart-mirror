"""Image validation and pre-processing (Pillow + OpenCV).

Nothing in this module fabricates a try-on result. It (a) validates uploads, (b) segments garment product
photos, and (c) re-textures a garment product photo with a store fabric swatch *before* it is sent to the
real try-on model – the model only accepts a garment image, so this is how a fabric choice reaches it.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class ImageValidationError(ValueError):
    pass


@dataclass
class ValidatedImage:
    image: Image.Image
    width: int
    height: int
    warnings: list[str] = field(default_factory=list)


def load_image(data: bytes, *, max_bytes: int, min_size: tuple[int, int] = (256, 256)) -> ValidatedImage:
    if not data:
        raise ImageValidationError("The file is empty.")
    if len(data) > max_bytes:
        raise ImageValidationError(f"The image is larger than {max_bytes // (1024 * 1024)} MB.")
    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format
        probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise ImageValidationError("The file is not a readable image.") from e
    except Image.DecompressionBombError as e:
        raise ImageValidationError("The image has too many pixels.") from e
    if fmt not in ALLOWED_FORMATS:
        raise ImageValidationError(f"Unsupported image format {fmt}; use JPEG, PNG or WebP.")
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    w, h = img.size
    if w < min_size[0] or h < min_size[1]:
        raise ImageValidationError(f"The image is too small ({w}x{h}); at least {min_size[0]}x{min_size[1]} is needed.")
    return ValidatedImage(img, w, h)


def limit_size(img: Image.Image, max_side: int) -> Image.Image:
    w, h = img.size
    s = max_side / max(w, h)
    if s >= 1:
        return img
    return img.resize((round(w * s), round(h * s)), Image.LANCZOS)


def to_jpeg_bytes(img: Image.Image, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


# --------------------------------------------------------------------------------------------------
# Customer photograph checks
# --------------------------------------------------------------------------------------------------

_hog = None


def _people_detector():
    """OpenCV's HOG pedestrian detector, or None when the installed OpenCV build lacks it (OpenCV 5 removed it)."""
    global _hog
    if _hog is None:
        if not hasattr(cv2, "HOGDescriptor"):
            _hog = False
        else:
            _hog = cv2.HOGDescriptor()
            _hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    return _hog or None


def assess_person_photo(img: Image.Image) -> list[str]:
    """Heuristic quality checks for a full-body try-on photo. Returns human-readable warnings (never blocks)."""
    warnings: list[str] = []
    w, h = img.size
    if h < w:
        warnings.append("The photo is landscape; a portrait, full-body photo gives the best results.")
    small = np.asarray(limit_size(img, 640).convert("L"))
    mean = float(small.mean())
    if mean < 55:
        warnings.append("The photo looks very dark.")
    elif mean > 215:
        warnings.append("The photo looks over-exposed.")
    sharp = float(cv2.Laplacian(small, cv2.CV_64F).var())
    if sharp < 25:
        warnings.append("The photo looks blurry.")
    detector = _people_detector()
    if detector is None:  # the AI worker's human parser validates the body later in any case
        return warnings
    rgb = cv2.cvtColor(np.asarray(limit_size(img, 640)), cv2.COLOR_RGB2BGR)
    rects, weights = detector.detectMultiScale(rgb, winStride=(8, 8), padding=(8, 8), scale=1.05)
    if len(rects) == 0:
        warnings.append("No full-body person was detected – make sure your whole body is in the frame.")
    else:
        i = int(np.argmax(weights)) if len(weights) else 0
        x, y, rw, rh = rects[i]
        if rh < 0.45 * rgb.shape[0]:
            warnings.append("You appear small in the frame – step a little closer.")
        if len(rects) > 1 and len(weights) > 1 and sorted(np.ravel(weights))[-2] > 1.0:
            warnings.append("More than one person may be in the photo.")
    return warnings


# --------------------------------------------------------------------------------------------------
# Garment segmentation (product photos on a plain background)
# --------------------------------------------------------------------------------------------------


def garment_mask(img: Image.Image) -> np.ndarray:
    """Foreground mask (uint8 0/255) of a garment photographed on a plain, light or uniform background."""
    rgb = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(rgb - bg, axis=2)
    spread = float(np.percentile(np.linalg.norm(border - bg, axis=1), 95))
    thr = max(18.0, spread * 2.0)
    mask = (dist > thr).astype(np.uint8) * 255
    k = max(3, (min(h, w) // 150) | 1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)), iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n > 1:
        keep = np.zeros_like(mask)
        areas = stats[1:, cv2.CC_STAT_AREA]
        biggest = areas.max()
        for i, a in enumerate(areas, start=1):
            if a >= 0.08 * biggest:
                keep[labels == i] = 255
        mask = keep
    # fill interior holes (e.g. white prints on the garment)
    flood = mask.copy()
    ff = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, ff, (0, 0), 255)
    mask = mask | cv2.bitwise_not(flood)
    coverage = mask.mean() / 255
    if coverage < 0.03 or coverage > 0.97:
        mask = _grabcut_fallback(rgb.astype(np.uint8))
    return mask


def _grabcut_fallback(rgb: np.ndarray) -> np.ndarray:
    """Background not separable by colour: GrabCut from a centred rectangle, on a downscaled copy (fast and
    bounded). A near-uniform image (no garment visible) degenerates GrabCut's colour models, so it gets the
    plain centred rectangle instead."""
    h, w = rgb.shape[:2]
    rect_mask = np.zeros((h, w), np.uint8)
    rect_mask[int(h * 0.05): int(h * 0.95), int(w * 0.05): int(w * 0.95)] = 255
    if float(rgb.reshape(-1, 3).std(axis=0).max()) < 4.0:
        return rect_mask
    s = min(1.0, 384 / max(h, w))
    small = cv2.resize(rgb, (max(8, int(w * s)), max(8, int(h * s))), interpolation=cv2.INTER_AREA)
    sh, sw = small.shape[:2]
    gc = np.zeros((sh, sw), np.uint8)
    rect = (int(sw * 0.05), int(sh * 0.05), int(sw * 0.9), int(sh * 0.9))
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), gc, rect, bgd, fgd, 3, cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        return rect_mask
    m = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
    m = (m > 127).astype(np.uint8) * 255
    return m if m.mean() > 255 * 0.03 else rect_mask


def dominant_hex(img: Image.Image) -> str:
    small = np.asarray(img.convert("RGB").resize((64, 64))).reshape(-1, 3).astype(np.float32)
    _, labels, centers = cv2.kmeans(small, 3, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    c = centers[np.bincount(labels.ravel()).argmax()]
    return "#{:02x}{:02x}{:02x}".format(*[int(v) for v in c])


# --------------------------------------------------------------------------------------------------
# Fabric transfer: re-texture the garment product photo with a fabric swatch
# --------------------------------------------------------------------------------------------------


def _tile(swatch: np.ndarray, out_h: int, out_w: int, tile_w: int) -> np.ndarray:
    sh, sw = swatch.shape[:2]
    tile_w = max(16, tile_w)
    tile_h = max(16, round(sh * tile_w / sw))
    tile = cv2.resize(swatch, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
    # mirror-tile to hide seams between repeats
    block = np.concatenate([tile, tile[:, ::-1]], axis=1)
    block = np.concatenate([block, block[::-1]], axis=0)
    reps_y = out_h // block.shape[0] + 1
    reps_x = out_w // block.shape[1] + 1
    return np.tile(block, (reps_y, reps_x, 1))[:out_h, :out_w]


def apply_fabric(garment: Image.Image, fabric: Image.Image, *, tile_scale: float = 0.25, mask: np.ndarray | None = None) -> Image.Image:
    """Replace the garment's surface with the fabric while keeping its folds, shadows and silhouette.

    shading = garment luminance / its median luminance (low-pass filtered to suppress the original print),
    output  = tiled fabric * shading inside the garment mask; the background is left untouched.
    Limitation: prints/logos on the source photo can ghost through; plain light-coloured base variants work best.
    """
    g = np.asarray(garment.convert("RGB")).astype(np.float32) / 255.0
    h, w = g.shape[:2]
    m = garment_mask(garment) if mask is None else mask
    mf = (m.astype(np.float32) / 255.0)[..., None]
    lum = cv2.cvtColor(g, cv2.COLOR_RGB2GRAY)
    inside = lum[m > 127]
    if inside.size == 0:
        raise ImageValidationError("Could not find the garment in its product photo.")
    ref = float(np.median(inside)) or 1e-3
    # Large-scale shading (folds) from a blurred luminance; fine detail (stitching) from a high-pass term.
    sigma = max(2.0, min(h, w) / 120)
    low = cv2.GaussianBlur(lum, (0, 0), sigma)
    detail = lum - cv2.GaussianBlur(lum, (0, 0), sigma / 2)
    shading = np.clip(low / ref, 0.25, 1.6) + np.clip(detail, -0.15, 0.15) * 1.5
    ys, xs = np.where(m > 127)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    gw = x1 - x0 + 1
    fab = np.asarray(fabric.convert("RGB")).astype(np.float32) / 255.0
    tiled = np.zeros_like(g)
    tiled[y0 : y1 + 1, x0 : x1 + 1] = _tile(fab, y1 - y0 + 1, gw, round(gw * tile_scale))
    # linear-light multiply
    lin = np.power(tiled, 2.2) * shading[..., None]
    textured = np.power(np.clip(lin, 0, 1), 1 / 2.2)
    edge = cv2.GaussianBlur(mf[..., 0], (0, 0), 1.2)[..., None]
    out = textured * edge + g * (1 - edge)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
