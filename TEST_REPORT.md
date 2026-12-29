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

## AI inference (real, Leffa, 30 steps, fp16)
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
