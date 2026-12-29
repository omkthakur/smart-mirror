# Smart Mirror – AI Virtual Trial Room

A touchscreen kiosk for clothing stores. A customer takes one photo, picks a garment, a colour and (optionally) one of
the store's real fabrics, and an **AI virtual try-on model generates a photo of them wearing it**. They compare it
with the original, try more looks, and scan a QR code to take the results home. Staff manage everything from a
browser-based admin panel.

> Image-based AI try-on, not a 3D avatar. The earlier 3D prototype is archived in `archive/` (see DEVELOPMENT_LOG.md).

## What is implemented

**Kiosk** (`http://localhost:5173/`, designed for a portrait 1080×1920 screen):
- Welcome screen.
- Camera capture with framing guide, countdown, retake and confirm, plus a photo-upload fallback.
- Categories, then garments with colour or design variants and product details.
- Real-fabric selection with a live preview of the re-textured garment.
- AI generation with real job status, retry and error reporting.
- Result screen with before/after slider, side-by-side view, saved looks and a looks strip.
- QR sharing with expiring, revocable links and a phone download page with "Delete my photos now".
- An idle timeout that deletes the customer's photo.

**Admin** (`http://localhost:5173/admin`):
- AI provider health, licences, errors and recent jobs.
- Categories (with AI garment class), garments, variant photo upload and linked fabrics.
- Fabric and pattern upload with exact model-input preview.
- Branding (name, logo, accent colour, welcome text) and kiosk settings (idle timeout, prices, currency).

**AI:**
- Local **Leffa** (MIT licence) GPU worker by default. Customer photos stay on the PC.
- Optional hosted **FASHN API** (paid, photos leave the store).
- CatVTON evaluation adapter (non-commercial licence).
- No mock generation anywhere: when the AI is unavailable, the kiosk says so.

See AI_MODEL_EVALUATION.md for model choice, licences and limitations, TECHNICAL_ARCHITECTURE.md for design, and
TEST_REPORT.md for verified results.

## Requirements

| Component | Requirement |
|---|---|
| OS | Windows 10/11 (tested on 11); Linux and macOS should work for backend and frontend |
| Node.js | 20+ (tested 26) |
| Python | 3.11+ (tested 3.14) |
| AI worker | NVIDIA GPU with ≥ 8 GB VRAM and a recent driver; ~16 GB RAM; ~20 GB disk for the venv and model weights |
| Camera | Any UVC webcam; the kiosk needs `localhost` or HTTPS for camera access |
| Network | Phones must reach the kiosk PC on the store Wi-Fi to use QR links |

## Install

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

This creates `backend\.venv`, installs packages and `npm install`, and writes `backend\.env` with a random
`SM_ADMIN_PASSWORD`. Open `backend\.env` to read or change the password.

Then set up the AI worker, which downloads about 15 GB of model weights (resumable):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-ai-worker.ps1
```

## Run

**Double-click `Start-SmartMirror.bat`.** On the first run it installs whatever is missing (packages, AI worker,
model weights). It then starts every service in a minimised window, waits until the AI model is loaded and opens the
kiosk in your default browser. Double-click `Stop-SmartMirror.bat` to stop everything.

| Service | Address | Notes |
|---|---|---|
| AI worker | 127.0.0.1:8100 | About 40 s to load the model; then ~15 s per look |
| Backend | 0.0.0.0:8000 | API docs at `/api/docs` |
| Kiosk, this PC | http://localhost:5173 | Kiosk at `/`, admin at `/admin` |
| Kiosk, phones/tablets | https://&lt;PC's Wi-Fi IP&gt;:5174 | Self-signed certificate: tap *Advanced → Proceed* once |

**Camera:** browsers only allow the camera on `https://` pages or on `localhost`. On the kiosk PC use
`http://localhost:5173` in Chrome or Edge and click *Allow* when asked. On other devices use the `https://…:5174`
address. On plain `http://<IP>:5173` the camera is blocked by the browser and the kiosk says so. The browser pane
inside the Claude app also blocks cameras; use a normal browser.

For a kiosk display, open `http://localhost:5173/` in Chrome or Edge fullscreen (`--kiosk`) on a portrait monitor.

## Configuration (`backend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `SM_ADMIN_PASSWORD` | – (admin disabled) | Admin panel password |
| `SM_TRYON_PROVIDER` | `leffa` | `leffa`, `catvton` (non-commercial, evaluation) or `fashn` (paid hosted API) |
| `SM_LEFFA_WORKER_URL` | `http://127.0.0.1:8100` | Local worker address |
| `SM_FASHN_API_KEY` | – | Required for `fashn`. Photos are sent to FASHN (see the evaluation doc) |
| `SM_PUBLIC_BASE_URL` | auto LAN IP | Base URL printed in QR codes |
| `SM_SESSION_TTL_MINUTES` | 30 | Sliding customer session lifetime |
| `SM_SHARE_TTL_HOURS` | 24 | QR link lifetime |
| `SM_DATABASE_URL` | SQLite in `backend/data` | Any SQLAlchemy URL, e.g. PostgreSQL |

## Test

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

This runs backend pytest (API, job lifecycle, sharing, deletion, admin, imaging), frontend typecheck, vitest and the
production build.

## Replacing the sample catalogue

The seeded garments and fabrics are **procedurally drawn samples**, marked "Sample" in the admin. They are not real
products. In the admin panel:
1. Create your categories and set each one's *AI garment class*.
2. Add garments and upload a front-view photo per colour or design: the garment alone, on a plain light background,
   at least 768×1024.
3. Upload fabric photos (flat, evenly lit, filling the frame) and link them to garments.
4. Delete or hide the samples.

Set `SM_SEED_SAMPLES=0` before first start to begin with an empty catalogue.

## Licence

MIT, see [LICENSE](LICENSE). The vendored Leffa code (`ai_worker/vendor/`) is also MIT. AI model weights are downloaded at setup and keep their own licences (see AI_MODEL_EVALUATION.md).
