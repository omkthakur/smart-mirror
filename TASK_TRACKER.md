# Task Tracker

Status: ✅ implemented and verified · 🟡 implemented, partially verified or with known limits · ⛔ blocked (external)
· ⬜ planned, not implemented. Evidence is in TEST_REPORT.md.

## Phase 1 – Audit and termination
| Task | Status | Evidence / notes |
|---|---|---|
| Audit the legacy 3D project | ✅ | DEVELOPMENT_LOG.md |
| Verified backup to `archive/legacy-3d-avatar-2026-12-21/` | ✅ | 137 files, SHA-256 compared, 0 mismatches |
| Remove obsolete code from the active tree | ✅ | Only the new structure remains |
| Record the termination | ✅ | DEVELOPMENT_LOG.md |

## Phase 2 – Foundation
| Task | Status | Evidence / notes |
|---|---|---|
| FastAPI app, configuration via `backend/.env` | ✅ | Runs; `/api/health` |
| SQLite database (SQLAlchemy 2, PostgreSQL-compatible models) | ✅ | pytest |
| Session management (hashed tokens, sliding expiry, explicit end) | ✅ | pytest |
| Private and public media storage separation | ✅ | pytest (cross-session access returns 404) |
| Schema migrations (Alembic) | ⬜ | `create_all` only; a schema change currently needs a fresh DB |

## Phase 3 – Customer kiosk
| Screen / feature | Status | Evidence / notes |
|---|---|---|
| Welcome (branding, steps, AI-offline notice) | ✅ | Browser |
| Camera capture: framing guide, countdown, retake, confirm | 🟡 | Camera permission prompt confirmed by the user on 2026-12-23 (HTTPS on port 5174 added for phones). The full capture flow still **needs a manual test** on the kiosk PC (procedure in TEST_REPORT.md). The camera error path (blocked permission) was verified. |
| Upload-a-photo fallback | ✅ | Browser |
| Photo validation and quality warnings | 🟡 | pytest. The OpenCV 5 build lacks the HOG person detector, so the "no person / small / several people" warnings are skipped. Brightness, blur and orientation checks still run. |
| Categories (14 configurable) | ✅ | Browser, pytest |
| Garments: photos, variants, colours, details, price | ✅ | Browser |
| Fabric selection with real swatch photos and live preview | ✅ | Browser, pytest |
| AI generation with real status, queue position, elapsed time, estimate, retry | ✅ | Browser with real Leffa; pytest for failure and retry |
| Result: before/after slider, side by side, save, looks strip | ✅ | Browser with a real result |
| Share: QR, expiry, finish | ✅ | Browser; QR decoded; phone page over LAN |
| Idle timeout deletes the photo and keeps only explicitly shared looks | ✅ | Bug found in the browser (the QR link was revoked) and fixed; the backend behaviour is covered by pytest |

## Phase 4 – AI
| Task | Status | Evidence / notes |
|---|---|---|
| Model evaluation (licences, hardware, capabilities) | ✅ | AI_MODEL_EVALUATION.md |
| Modular adapter (leffa / catvton / fashn), no mock adapter | ✅ | pytest (unavailable provider fails honestly) |
| Local Leffa GPU worker, upper body (VITON-HD) | ✅ | Real inference, about 15 s per image on the RTX 4060 (15 steps + reference reuse; was ~40 s at 30 steps) |
| Leffa lower body and dresses (DressCode) | see TEST_REPORT.md | |
| Fabric transfer before inference | ✅ | Tartan shirt generated in the browser end to end |
| FASHN hosted adapter | ⛔ | Implemented, **untested**: needs a paid API key from the store (`SM_FASHN_API_KEY`) |
| CatVTON adapter | 🟡 | Protocol-compatible adapter only; no CatVTON worker is bundled (non-commercial licence) |

## Phase 5 – Results and sharing
| Task | Status | Evidence / notes |
|---|---|---|
| Secure share links (HMAC, expiry, revoke, noindex, no-store) | ✅ | pytest |
| Phone page with downloads and self-delete | ✅ | Browser (mobile viewport, LAN IP) |
| Friendly expired-link page | ✅ | Browser |
| Purge expired data; job history kept without images | ✅ | pytest |

## Phase 6 – Store administration
| Task | Status | Evidence / notes |
|---|---|---|
| Password login (signed bearer token) | ✅ | pytest, browser |
| Overview: providers, licences, errors, jobs, configuration | ✅ | Browser |
| Categories CRUD with AI garment class | ✅ | pytest |
| Garments CRUD, variant photo upload, fabric links | ✅ | pytest, browser |
| Fabric upload, edit, preview | ✅ | pytest, browser |
| Branding and kiosk settings, logo | ✅ | pytest (branding); logo upload not exercised in the browser |
| Multi-store administration UI | ⬜ | The data model has `store_id`; the UI is single-store |

## Sample catalogue (2026-12-30)
| Task | Status | Evidence / notes |
|---|---|---|
| 32 printed sample garments across 11 categories, 2–3 colourways each | ✅ | Contact sheet reviewed; loaded into the live DB |
| Printed garments try on with the real AI | ✅ | 21 garments tried on 3 people (prints, stripes, checks transfer well) |
| Old sample set replaced automatically on existing installs | ✅ | pytest `test_sample_catalogue_refresh_keeps_store_garments` |
| Kiosk browse → detail → try-on with a printed kurta | ✅ | Browser, real Leffa |
| Sarees / lehengas samples | ⬜ | Not drawable as flat art; need real photos |

## Phase 7 – Testing and docs
| Task | Status | Evidence / notes |
|---|---|---|
| Backend pytest | ✅ | 31 passed |
| Frontend tsc, vitest, build | ✅ | 11 passed; build OK |
| Real end-to-end journeys | ✅ | Browser + API, real Leffa |
| Documentation set | ✅ | README, PROJECT_PLAN, TECHNICAL_ARCHITECTURE, AI_MODEL_EVALUATION, TEST_REPORT, DEVELOPMENT_LOG |

## Known limitations
1. **Pose:** VITON-HD expects a front-facing person. A three-quarter or side pose noticeably reduces colour fidelity (navy came out periwinkle). The capture screen instructs customers to face the screen; there is no automatic pose check yet.
2. **Long upper garments:** with the `upper_body` class, the mask stops at the waist, so kurtas, sherwanis and long jackets come out hip-length. See TEST_REPORT.md for the DressCode comparison.
3. **Ethnic and draped wear** (sarees, lehengas, dupattas) is outside the training data of all public models; quality must be validated per garment.
4. **Sample catalogue** artwork is drawn in code: 32 printed garments that look like flat illustrations, not photographs. The AI transfers the prints well (see TEST_REPORT.md), but blazers come out as fitted tops without lapels, and sarees and lehengas have no samples at all (a flat drawing cannot show drape). Real product photos give the best results.
5. **Speed:** about 15 s per image on a laptop RTX 4060 (15 steps, `SM_LEFFA_STEPS`); one image at a time (FIFO). The garment "as photographed" starts generating as soon as the customer opens the fabric screen; choosing a fabric cancels it, but if it is already on the GPU the fabric look waits for it (up to ~15 s extra).
6. **Windows Smart App Control** blocked the optional `kernels` package's native DLL. It was removed from the worker venv; it is not needed. The security setting was not changed.
7. Python 3.14 is the only interpreter on the test PC; OpenCV 4 has no wheel for it, so OpenCV 5 is used (see item 2 of Phase 3).
