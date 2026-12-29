# Test Report – 2026-12-21

Hardware: i7-12700H, 15.6 GB RAM, RTX 4060 Laptop (8 GB), Windows 11, Python 3.14, Node 26.

## Automated tests
| Suite | Result |
|---|---|
| Backend pytest (`backend/tests`): API, sessions, photo validation, job lifecycle, honest failure without provider, retry, sharing (expiry, revoke, phone delete, finish with and without keep), purge with job history kept, admin auth and CRUD, imaging (masks, GrabCut bounds, fabric transfer) | **25 passed** |
| Frontend `tsc --noEmit` | 0 errors |
| Frontend vitest (camera crop, error classification, reducer) | **11 passed** |
| Frontend `vite build` | OK |

The pytest job tests use a clearly labelled test double, injected via `jobs.set_adapter_override`. The application
itself has no mock adapter.

## Printed sample catalogue (2026-12-30)
32 new sample garments drawn in code (`backend/app/catalog_art.py`, `catalog_data.py`). Tried on with the real worker
(15 steps, fast, body-preserve), on two sample models and the customer phone photo, about 15–16 s each:

| Garments | Result |
|---|---|
| Garden Bloom Tee, Riviera Stripe Tee, Heritage Paisley Shirt, Madras Check Shirt, Hawaiian Camp Shirt | Print, stripes and checks reproduced closely; collars and buttons kept |
| Ikat Bomber, Chikan Bomber | Good; ribbed cuffs and hem kept |
| Pinstripe Suit Jacket, Madras Summer Blazer | Fabric right, but rendered as a fitted top without lapels (model limitation) |
| Jaipur Block-Print Kurta, Royal Brocade Sherwani (phone photo) | Good, including the printed hem border |
| Glen Check Trousers, Block-Print Palazzo | Good where the legs are in the photo |
| Wildflower Midi Dress, Polka Wrap Dress | Print right; length limited by how much of the body the photo shows |
| Ikat Weave Kurta, Bandhani A-Line Kurti on the pink-haired sample model | Pale patches at the shoulders and sleeves. Without body-preserve the sleeves are clean, so the patches come from clamping the repaint area to a slim, short-sleeved body. A wider sleeve allowance was tried and made it worse, so it was reverted. Open issue |
| Brocade Nehru Jacket (sleeveless) | Showed bare arms: dropped from the catalogue |

Body-preserve change found by this testing: the customer's current top is now always inside the repaint area, so the
old garment is no longer pasted back at the shoulders (fixed a white-shoulder artefact on the plain Straight Kurta).
Rendering the ~70 colourways takes ~40 s once, on the first start or when the sample set changes.

## Body-shape fix (2026-12-29)
Problem reported from a phone test: the AI made a slim customer look bulkier (thicker arms, wider chest, heavier jaw),
lost his bracelets and garbled a person in the background. Cause: Leffa repaints a generous area (torso plus 60 px arm
strokes), and pixels outside it drift through the VAE.

Fix (`ai_worker/preserve.py`, on by default, `preserve=0` disables it per request): the repaint area is clamped to the
customer's silhouette plus ~11 px (dresses/kurtas may flare ~60 px below the hip line), other people are excluded, and
every pixel outside the area is copied back exactly from the photo. No measurable time cost (15.4-16.3 s per look).

Same seed, before vs after: phone photo with linen tee, Oxford shirt and kurta: real build, face, beard and background
person restored, no ghosting. Sample photos: T-shirt, jeans and front-facing kurta: same or better. A first attempt
(pasting the original arms back after generation) caused see-through sleeve edges and was replaced; a first dresses
margin of ~38 px caused a pink haze beside the shoulders and was replaced by the hip-line rule.
Known limits: bracelets/watches inside the repaint area are still redrawn; side-on poses (sample kurta on a
three-quarter pose) stay poor with or without the fix. Tests: 3 new unit tests (backend suite 29 passed).

## Speed-up (2026-12-29): 15 steps + reference reuse
Same seed, same person, RTX 4060; worker-side time per image.

| Garment (class) | 30 steps, no reuse | 15 steps + reuse | Visual difference |
|---|---|---|---|
| T-shirt (upper) | 38 s | 15 s | none noticeable (logo, collar stripes intact) |
| Kurta (dresses) | 60 s (incl. model swap) | 16 s | none noticeable |
| Jeans (lower) | 38 s | 15 s | none noticeable |
| Oxford in tartan fabric (upper) | 44 s | 16 s | none noticeable; check lines kept |

Early start, tested in the browser: opening "Choose fabric" begins the as-photographed look; after 16 s of browsing,
"Try it on" showed the result **1.4 s** later. API test: choosing a fabric cancels the early job (status `cancelled`,
result discarded, 404); the fabric look then took 28.9 s because it queued behind the early job already on the GPU.
Tests: backend 26 passed (new: cancelling a running job discards its result), frontend 12 passed.

## AI inference (real, Leffa, 30 steps, fp16) – before the speed-up
| Measurement | Value |
|---|---|
| Worker load (preprocessors + VITON-HD) | ~30 s |
| VRAM resident / peak during generation | 4.4 GB / ~7.7 GB of 8 GB |
| Upper body (VITON-HD), per image | 38–42 s |
| Lower body and dresses (DressCode), per image | 40–41 s (first call, which includes the model load: 60 s) |
| Switching models (DC → HD) | about +8 s |
| Preprocessing (parsing, pose, DensePose) | ~2.4 s |
| System commit with both models cached | 32.9 / 38.5 GB (tight on a 16 GB machine) |

Real results were verified visually:
- Leffa's example T-shirt; the sample tee, shirt, blazer and kurta (upper body);
- jeans and chinos (lower body); midi dress and kurta (full-length);
- fabric transfer: Oxford shirt in tartan and in gingham.

In every result the face, hair, pose and background are preserved.

Quality findings:
- A three-quarter or side pose reduces colour fidelity: a navy tee came out periwinkle, while a frontal pose
  matched it.
- Upper-body masks make long garments hip-length, which is why kurtas now use the full-length class.
- The crude procedural sample art loses details such as blazer lapels and adds edge artefacts on the chinos.

## End-to-end journeys
| Journey | Result |
|---|---|
| Browser: welcome → upload photo → Shirts → Oxford → fabric (tartan preview) → generate → result (slider, side by side) → save → QR | ✅ |
| QR decoded from a screenshot gives `http://<LAN IP>:5173/s/<token>`; the phone page opens over the LAN in a mobile viewport | ✅ |
| Phone page "Delete my photos now" → deleted page; the link then shows a friendly expired page | ✅ |
| API: 3 looks (DressCode + VITON-HD + fabric) → share → finish with keep_shared → kiosk photo 401, shared image 200 | ✅ |
| AI worker offline: welcome notice, job fails with the real error, retry and choose-another offered, no image | ✅ |
| Admin: overview (providers, licences, errors), garments, fabrics with preview | ✅ |

## Bugs found by testing and fixed
- OpenCV 5 photo-check crash (500 on upload).
- GrabCut hang on uniform garment photos.
- Idle timeout revoked QR links the customer had just been given.
- Purge deleted job history, which broke the admin history and the time estimate.
- Raw JSON shown on expired phone links.
- Kiosk frame shifted by scroll-into-view.
- Blob URL leak on retry.
- Windows Smart App Control blocked the optional `kernels` DLL; the package was removed (the setting was not
  changed).

## Not verified / manual procedures still required
1. **Live camera capture.** 2026-12-23: the user confirmed the browser now asks for camera permission
   (`localhost` / `https://<IP>:5174`). The rest of the capture checks below remain manual. The browser pane blocks cameras. On the kiosk PC, open `http://localhost:5173`, allow the
   camera, then check: the countdown, the captured portrait photo (not mirrored), retake and confirm, unplugging
   the camera (a "disconnected" message should appear), and choosing another camera.
2. **Idle timeout after the fix:** on the share screen, wait more than 135 s, then open the QR link. It should still
   work. The backend behaviour is covered by pytest; the full UI wait was not re-run.
3. **Real phone on the store Wi-Fi.** Phone browsers need HTTPS for the camera, so on a phone over HTTP only photo
   upload works.
4. The **FASHN adapter** is untested (no API key).
5. Logo upload in the admin was not exercised in the browser.
