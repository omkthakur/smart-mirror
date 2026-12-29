# Technical Architecture – Smart Mirror AI Virtual Trial Room

## Overview

```
 Portrait touchscreen kiosk (1080×1920)          Customer phone (same Wi-Fi)
 ┌──────────────────────────────┐                ┌────────────────────────┐
 │ React + Vite + Tailwind      │                │ /s/<token> HTML page   │
 │ Framer Motion, getUserMedia  │                │ (server-rendered)      │
 │  /       kiosk               │                └───────────┬────────────┘
 │  /admin  store admin         │                            │ HTTPS/HTTP (LAN)
 └──────────────┬───────────────┘                            │
                │ REST (JSON / multipart), polling           │
 ┌──────────────▼────────────────────────────────────────────▼──────────────┐
 │ FastAPI backend  (backend/app, :8000)                                    │
 │  routes/kiosk   sessions, photo, catalogue, try-on jobs, fabric preview  │
 │  routes/share   QR links, phone page, image download, self-delete        │
 │  routes/admin   catalogue CRUD, uploads, branding, health, events        │
 │  jobs.py        try-on worker thread (FIFO) + janitor thread (purge)     │
 │  imaging.py     validation, quality checks, garment mask, fabric transfer│
 │  ai/            adapter interface → leffa | catvton | fashn              │
 │  SQLite (SQLAlchemy, WAL) · media/catalog (public) · media/private       │
 └──────────────┬──────────────────────────────────────┬────────────────────┘
                │ HTTP multipart (127.0.0.1:8100)      │ HTTPS (optional)
 ┌──────────────▼───────────────┐            ┌─────────▼──────────┐
 │ ai_worker/server.py (own venv)│            │ FASHN API (paid)   │
 │ Leffa (MIT), PyTorch CUDA     │            └────────────────────┘
 │ DensePose · parsing · OpenPose│
 └──────────────────────────────┘
```

The heavy GPU stack is a **separate process with its own Python environment**. The backend stays light and keeps
working (catalogue, admin, honest "offline" status) when the GPU worker is down. Another model can then be dropped
in behind the same two-endpoint protocol.

## Customer flow and state

The screen state machine lives in `frontend/src/kiosk/state.tsx`, using `useReducer`:

`welcome → capture → categories → garments → (fabric) → generating → result ⇄ share`

1. **Welcome:** `POST /api/sessions` returns a random 256-bit session token. Only its HMAC is stored, and the token is
   kept in memory, never in localStorage.
2. **Capture:**
   - `getUserMedia` at an ideal 1920×1080. The preview is mirrored; the stored photo is not.
   - Framing guide and a 3-second countdown.
   - The frame is cropped to portrait 3:4 and shown for review, with retake.
   - **Only on "Use this photo"** is it uploaded (`POST /api/sessions/me/photo`). The upload is validated (type, size,
     dimensions) and quality-checked; warnings are advisory.
   - Camera errors are classified: denied, none, busy, insecure context, disconnected. The "upload a photo instead"
     fallback is always available.
3. **Categories / garments:** `GET /api/catalog` returns only active categories that have garments, and garments
   that have at least one photo variant.
4. **Fabric:**
   - Shown only when the garment has linked fabrics.
   - `GET /api/fabric-preview` returns the re-textured garment, which is exactly what the model will receive.
5. **Generating:** `POST /api/sessions/me/tryon` returns 202 and a job. The kiosk polls `GET /api/jobs/{id}` every
   1.2 s and shows only real data:
   - the stage (`queued → preparing → generating → finishing`);
   - the queue position and elapsed time;
   - the median duration of recent jobs.

   There is no simulated progress bar.
6. **Result:** the result image is fetched through the session-authenticated endpoint as a blob URL. The screen
   offers a before/after slider, side-by-side view, saved looks and a looks strip.
7. **Share:**
   - `POST /api/sessions/me/share` returns a link token and a QR SVG. The link expires after `SM_SHARE_TTL_HOURS`
     (default 24 h), can be revoked, and is noindex/no-referrer.
   - The phone page offers downloads and a **"Delete my photos now"** button.
   - "Finish" calls `DELETE /api/sessions/me?keep_shared=true|false`.
8. **Idle guard:**
   - After `idle_timeout_seconds` without a touch, a 15-second "Still there?" prompt appears; then the session ends
     and the photo is deleted.
   - The guard is not active on the welcome or generating screens.

## Backend modules

| Module | Responsibility |
|---|---|
| `config.py` | Environment and `backend/.env` settings (`SM_*`). Real environment variables win. |
| `db.py`, `models.py` | SQLAlchemy 2 models: Store, Category, Garment, GarmentVariant, Fabric (m2m garment_fabrics), KioskSession, TryOnJob, ShareLink, EventLog. SQLite by default; `SM_DATABASE_URL` accepts PostgreSQL unchanged. |
| `security.py` | Random tokens with HMAC-SHA256 storage (key: `SM_SECRET_KEY`, or generated into `data/.secret_key`). Signed 8 h admin bearer tokens. Constant-time password check. |
| `storage.py` | Path-safe storage. `media/catalog` is served statically; `media/private/<session>` (customer photos, results) is **never mounted** and is served only by authorised endpoints with `Cache-Control: no-store`. |
| `imaging.py` | Upload validation, photo quality warnings, garment segmentation, fabric transfer, dominant colour. |
| `jobs.py` | Single FIFO worker thread: the GPU processes one image at a time. Persisted job states; jobs interrupted by a restart are re-queued. A janitor purges expired sessions every 60 s and keeps sessions that have a live share link. |
| `ai/base.py` | `TryOnAdapter` interface: `status()`, `run(input, progress)`; `TryOnError(retryable)`. |
| `ai/http_worker.py` | Adapter for local GPU workers (`/health`, `/tryon`). |
| `ai/fashn.py` | FASHN hosted API adapter (run + poll). |
| `seed.py`, `catalog_data.py`, `catalog_art.py`, `sample_assets.py` | On first run: store, the 14 requested categories, sample swatches and the **32-garment "Signature Prints" sample collection**, drawn in code (`catalog_art.py`: garment parts with volume shading, seams and buttons, filled with original prints such as florals, paisley, block print, ikat, bandhani, chikankari-style, brocade, checks and stripes). All flagged `is_sample`. On later starts, if the sample set in the database is from an older release (`SAMPLE_COLLECTION` differs), only the sample garments are replaced; store-added garments are never touched, and nothing is re-added if the store deleted every sample. |

### Data retention

| Data | Lifetime |
|---|---|
| Original photo | Session only (default 30 min sliding), or until "Finish" or idle timeout |
| Unshared results | Deleted at "Finish", idle timeout or session expiry |
| Shared results | Until the share link expires or is revoked, or the customer deletes them from their phone |
| Garment input images (re-textured) | Deleted with the session |
| Event log | Kept (no images, no personal data) |

## AI worker (`ai_worker/server.py`)

- Loads DensePose (vendored pure-Python detectron2), human parsing (ONNX Runtime) and OpenPose, then the Leffa
  VITON-HD model in fp16.
- The DressCode model is loaded on first lower-body or dress request. **Only one try-on model is resident on the GPU
  at a time**; the other is parked in system RAM.
- `/tryon` pipeline:
  1. Letterbox the person to 768×1024.
  2. Parse the body and detect pose at 384×512.
  3. Build the garment-agnostic mask (HD or DC variant).
  4. Run DensePose.
  4b. Clamp the repaint mask to the customer's own silhouette (+~11 px; dresses may flare below the hips) and
      exclude other people (`ai_worker/preserve.py`).
  5. Run Leffa diffusion: 15 steps (`SM_LEFFA_STEPS`), guidance 2.5, reference-feature reuse on (`SM_LEFFA_FAST`,
     Leffa's `ref_acceleration`).
  6. Crop back to the original framing and return a PNG with an `X-Inference-Seconds` header.
- Errors: a 507 on GPU out-of-memory and a 503 while loading. The backend maps these to retryable job failures.

## Frontend structure

```
frontend/src/
  main.tsx              routes: / (kiosk), /admin/* (lazy-loaded)
  api/                  typed client, ApiError, admin token (sessionStorage)
  kiosk/                KioskApp (bootstrap, idle guard), state, camera utils, ui kit
    screens/            Welcome, Capture, Categories, Garments, FabricPicker, Generating, Result, Share
  admin/                AdminApp (login, nav), Overview, Garments, Categories, Fabrics, Store
```

The kiosk renders a fixed 1080×1920 design scaled to fit any window (`KioskFrame`). Store branding is set at runtime:
the accent colour via the `--accent` CSS variable, plus the logo, name and welcome text. The vite dev server proxies
`/api`, `/media`, `/s/` and `/share-deleted` to the backend.

## Security notes

- Admin is disabled (503) unless `SM_ADMIN_PASSWORD` is set. No secrets are present in frontend code.
- Session and share tokens: 256-bit random, stored only as HMACs, compared in constant time.
- Customer images are never public URLs, are always `no-store`, and are accessible only with the session token or a
  live share token.
- QR links use the LAN address. In production, put the backend behind HTTPS, set `SM_PUBLIC_BASE_URL`, and restrict
  `SM_CORS`.
