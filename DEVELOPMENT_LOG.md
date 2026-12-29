# Development Log

## 2026-12-21 — Termination of the 3D-avatar implementation

**Decision:** the product was redefined as an image-based AI virtual trial room. The previous implementation was a
3D avatar simulator:
- React Three Fiber avatar;
- procedural GLB garments skinned to a rig;
- MediaPipe pose retargeting;
- JSON-file FastAPI backend.

It was working and tested (tsc, 32 vitest tests, 9 pytest tests), but it is the wrong product. Patching it was
rejected in favour of a clean rebuild.

**Audit findings:**

| Area | Decision |
|---|---|
| Frontend | Three.js/R3F scene, avatar rig, garment meshes, MediaPipe pipeline: all specific to 3D. Terminated. |
| Backend | Flat JSON outfit store; no database, sessions or image handling. Terminated. |
| Camera | Camera enumeration and permission-error handling: the *patterns* were reused (rewritten) in `frontend/src/kiosk/camera.ts`. |
| Assets | Procedural GLB garments only. Not reusable for image try-on. |
| Secrets | None existed. |

**Backup:**
- `archive/legacy-3d-avatar-2026-12-21/`: 137 files, copied with robocopy, then **SHA-256 verified with 0
  mismatches**, plus `ARCHIVE_README.md`.
- Excluded: `node_modules`, `.venv` and build output, which can be recreated.
- Only after verification were the old frontend, backend, scripts, docs, tests and assets removed from the active
  tree. `backend/.venv` was kept; it is just a Python environment.

## 2026-12-21 — Rebuild

**Model research.** The following were evaluated (details in AI_MODEL_EVALUATION.md):
- IDM-VTON, CatVTON, OOTDiffusion, FitDiT: all non-commercial (CC BY-NC-SA or similar).
- Leffa: MIT for code and weights, so it was selected as the default local model.
- FASHN API: a paid, commercial hosted option.

**Fabric.** No model takes a fabric reference, so fabric selection is implemented as luminance-preserving
re-texturing of the garment photo *before* inference. It is shown to customers and admins as a preview of exactly
what the model receives.

**Backend:**
- FastAPI and SQLAlchemy over SQLite in WAL mode.
- HMAC-hashed session and share tokens; private media is never statically mounted.
- A single FIFO GPU job worker and a janitor that purges expired data.
- An adapter layer with no mock adapter.
- Procedurally drawn, clearly flagged sample catalogue.

**AI worker:**
- A separate venv with PyTorch 2.14.1+cu126; the official Leffa source is vendored (MIT).
- Models are built in fp16 and the checkpoint is memory-mapped, keeping RAM within a 16 GB machine.
- One model is resident on the 8 GB GPU; the other is swapped in from RAM.

**Frontend:** React 19, Vite 8, Tailwind 4, Framer Motion 15.
- The kiosk is a fixed 1080×1920 design scaled to fit.
- Eight screens, an idle guard, and a lazy-loaded admin app.

### Problems found and fixed

| Problem | Fix |
|---|---|
| `/s/deleted` route clashed with `/s/{token}` | Moved to `/share-deleted` |
| `apply_fabric` edge-feather produced the wrong array shape | Blur 2-D then expand |
| OpenCV 5 removed `HOGDescriptor` (500 on photo upload) | Person detector is optional; the advisory check is skipped when unavailable. Downgrading to OpenCV 4 was attempted but pip began a source build on Python 3.14, so it was abandoned. The AI worker's human parser validates the body anyway. |
| GrabCut fallback hung on near-uniform garment photos (found by a new admin CRUD test) | Uniform-image guard; GrabCut runs on a ≤384 px copy and its mask is upscaled |
| Programmatic scroll-into-view shifted the scaled kiosk frame | `overflow: clip` on frame containers |
| PowerShell 5 `-Encoding utf8` writes a BOM | launch.json rewritten BOM-free; `.env` read with `utf-8-sig` |
| "Finish" needed to keep shared looks but delete everything else | `DELETE /api/sessions/me?keep_shared=true` deletes the original photo, garment inputs and unshared results; the janitor keeps sessions that have a live link |
| Welcome screen "offline" notice overlapped the steps | Tightened vertical rhythm |
| Admin grid cards too narrow at laptop widths | Auto-fill grid columns |

## 2026-12-29 – Faster try-ons
- **Decision:** default Leffa to 15 denoising steps with reference-feature reuse (`ref_acceleration`) instead of 30
  steps without it. Measured ~15 s instead of ~38–44 s per look with no visible quality loss on a T-shirt, kurta, jeans
  and a tartan-fabric shirt. Configurable with `SM_LEFFA_STEPS` and `SM_LEFFA_FAST` in `backend/.env`.
- **Early start:** opening the fabric screen starts the garment "as photographed" in the background. "Try it on" without a
  fabric reuses that job; choosing a fabric cancels it via the new `POST /api/jobs/{id}/cancel`. A job cancelled while on
  the GPU runs to completion (diffusion cannot be interrupted) and its files are deleted instead of kept.
- Files: `ai_worker/server.py`, `backend/app/{config.py,jobs.py,routes/kiosk.py,ai/http_worker.py,ai/registry.py}`,
  `backend/.env.example`, `frontend/src/kiosk/{state.tsx,screens/useStartTryOn.ts,screens/Garments.tsx,screens/FabricPicker.tsx}`,
  `frontend/src/api/client.ts`, tests.
- Not done: the Gemini engine for sarees/lehengas is a separate, untracked prototype (`gemini-mirror/`) and needs
  billing; it is not wired into this app.

## 2026-12-29 – Keep the customer's real body shape
- **Problem:** results made a slim customer look heavier and lost bracelets; a person in the background was garbled.
- **Tried first:** parse the generated image and paste the original arms back outside the new garment. Rejected: where
  the AI moved or reshaped an arm, the pasted arm clashed with the new sleeve (see-through edges), and the torso stayed bulky.
- **Fix:** `ai_worker/preserve.py` clamps Leffa's repaint mask to the main person's silhouette before inference and
  copies every pixel outside the mask back afterwards. Dresses: tight above the hip line, ~60 px flare allowed below
  it (a uniform ~38 px margin produced a haze beside the shoulders).
- Files: `ai_worker/preserve.py` (new), `ai_worker/server.py`, `backend/tests/test_preserve.py` (new).

## 2026-12-30 – Printed sample catalogue
- **Request:** better-looking clothes with good prints, about 30 options. The user chose free in-code artwork over
  paid AI-generated product photos.
- **New:** `backend/app/catalog_art.py` draws garments from parts (body, sleeves, collars, cuffs, ribbing, borders)
  with volume shading, folds, seams, top-stitching, buttons, zips and rivets, filled with original procedural prints
  (floral, ditsy, tropical, paisley, block print, ikat, bandhani, chikankari-style, brocade, polka, geometric, Breton,
  pinstripe, madras, glen check, denim). Tops are widened and shortened to real product proportions.
  `backend/app/catalog_data.py` lists 32 garments in 11 categories with 2–3 colourways each ("Signature Prints").
- **Rollout:** `seed()` now replaces an older sample set on existing installs (keyed by `SAMPLE_COLLECTION`); store
  garments are untouched. The live database was backed up first and refreshed.
- **AI testing found:** (1) a sleeveless Nehru jacket comes out with bare arms, so it was dropped; (2) Leffa's dress mask
  can miss the shoulders of the customer's current top, and body-preserve then pasted the old top back. `preserve.py`
  now always repaints the customer's current clothing. A wider sleeve allowance for dresses was tried and reverted (worse).
- Files: `backend/app/{catalog_art.py,catalog_data.py,seed.py}`, `ai_worker/preserve.py`, `backend/tests/{test_api.py,test_preserve.py}`.
