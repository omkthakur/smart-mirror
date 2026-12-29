# AI Model Evaluation – Image-Based Virtual Try-On

Evaluated 2026-12-21 for the Smart Mirror kiosk. Requirement: a photo of the customer plus a garment image in, and a
realistic photo of the **same customer** wearing that garment out. It must run on store hardware or a documented
service, and its licence must allow use in a commercial store.

## Test hardware

| Item | Value |
|---|---|
| CPU | Intel i7-12700H |
| RAM | 15.6 GB |
| GPU | NVIDIA RTX 4060 Laptop, 8 GB VRAM (driver 555.97) |
| OS | Windows 11 |
| Python | 3.14 (the only interpreter installed) |
| PyTorch | 2.14.1 + CUDA 12.6 (verified `torch.cuda.is_available() == True`) |

## Candidates

| Model | Base | Garment classes | Licence (code / weights) | Commercial use | Local on 8 GB? | Notes |
|---|---|---|---|---|---|---|
| **Leffa** (franciszzj/Leffa, CVPR 2025) | SD 1.5 inpainting, 2 UNets with flow-field attention | Upper body (VITON-HD ckpt); upper, lower and dresses (DressCode ckpt) | **MIT / MIT** | **Yes** | Yes, in fp16 with one checkpoint resident (see measurements) | Also does pose transfer (unused). Needs DensePose, human parsing (ONNX) and OpenPose preprocessing; all are included. |
| CatVTON (Zheng-Chong/CatVTON) | SD 1.5 inpainting, concatenation, 899M params | Upper, lower, overall | CC BY-NC-SA 4.0 | **No** | Yes (author: < 8 GB in bf16 at 1024×768) | Strong quality and light, but non-commercial. Supported only as an *evaluation* adapter (`SM_TRYON_PROVIDER=catvton`). The project page link returned 404 during evaluation, so the weights page on Hugging Face is the reference. |
| IDM-VTON (yisol/IDM-VTON) | SDXL inpainting + IP-Adapter + GarmentNet | Upper body (VITON-HD); DressCode variant | CC BY-NC-SA 4.0 | **No** | Unlikely: SDXL plus two UNets; no official 8 GB figure | High quality, but non-commercial and heavy. Not integrated. |
| OOTDiffusion | SD 1.5 | Upper (HD), full (DC) | CC BY-NC-SA 4.0 | **No** | Yes | Non-commercial. Not integrated. |
| FitDiT | SD3 / DiT | Upper, lower, dresses | Non-commercial | **No** | No (≥ 12 GB recommended) | Not integrated. |
| **FASHN API** (hosted) | Proprietary | Tops, bottoms, one-pieces (auto-detects) | Commercial API terms | **Yes** | n/a (cloud) | Paid: $0.075 per credit, $7.50 minimum purchase; `tryon-max` costs 1–3 credits per image, about 10–55 s. **Customer photos leave the store.** Output files are deleted from the CDN after 3 days; request records are not deleted automatically. Integrated as `SM_TRYON_PROVIDER=fashn`, **untested: needs an API key from the store**. |

### Selection

**Leffa is the default provider.** It is the only open model found whose code *and* weights are MIT-licensed. It runs
locally, so customer photos never leave the kiosk PC. It also covers all three garment classes the catalogue uses
(upper body, lower body, full-length).

The adapter layer (`backend/app/ai/`) makes the provider a configuration switch:

| `SM_TRYON_PROVIDER` | Adapter | Where it runs |
|---|---|---|
| `leffa` (default) | `HttpWorkerAdapter` → `ai_worker/server.py` | Local GPU, separate process and venv |
| `catvton` | `HttpWorkerAdapter` → a CatVTON worker exposing the same `/health` + `/tryon` protocol (not bundled) | Local GPU; **evaluation only, NC licence** |
| `fashn` | `FashnAdapter` | FASHN cloud API |

There is **no mock or demo adapter** in the application. If the selected provider is unavailable:
- the kiosk shows an "AI service offline" notice;
- jobs fail with the real error;
- the admin overview shows the provider's health.

## Category mapping

Store categories map to the model's garment class. The mapping is editable per category in the admin panel.

| Class | Categories (default seed) | Leffa checkpoint |
|---|---|---|
| `upper_body` | Shirts, T-Shirts, Jackets, Blazers, Suits (jacket) | VITON-HD (`virtual_tryon.pth`) |
| `lower_body` | Trousers, Jeans | DressCode (`virtual_tryon_dc.pth`) |
| `dresses` | Dresses, Kurtas, Kurtis, Sherwanis, Sarees, Lehengas, Other ethnic wear | DressCode (`virtual_tryon_dc.pth`) |

Kurtas, kurtis and sherwanis use the full-length class. Tested: as `upper_body`, a kurta came out hip-length; as
`dresses`, it came out at its proper thigh length.

**Limitation:** the public try-on models are trained on Western-style tops, bottoms and dresses (VITON-HD, DressCode).
Draped garments are outside their training distribution, so results will be approximate. This applies to sarees and
dupattas, and to multi-piece ethnic sets such as lehenga + choli + dupatta, or kurta + churidar. A store that relies on
ethnic wear should validate output quality per garment before offering it on the kiosk; the admin can hide any
garment. Fine-tuning Leffa on a store-specific ethnic-wear dataset is the documented upgrade path. It is **not done**.

## Fabric and pattern selection

**None of the evaluated models accepts a separate fabric or texture reference image.** Each one conditions on a
single garment image.

The strongest honest alternative, implemented in `backend/app/imaging.py::apply_fabric`, re-textures the garment
photo itself:
1. Segment the garment from its product photo (plain-background thresholding, with a GrabCut fallback).
2. Extract the garment's shading from its luminance: a low-frequency fold/shadow field plus high-frequency detail.
3. Tile the admin-uploaded fabric photo (mirror tiling, admin-adjustable scale) across the garment.
4. Multiply in linear light, so folds, seams and shadows stay, and feather the edges.
5. Send this re-textured garment image to the real try-on model.

The customer sees this exact re-textured garment on the fabric screen before generating, labelled as a fabric preview.
The admin sees the same image under *Fabrics → preview*. Known limitations:
- Mirror tiling makes directional prints symmetric.
- Weave scale is approximate.
- The model may soften very fine patterns.

## Measurements (RTX 4060 Laptop 8 GB)

See TEST_REPORT.md, section "AI inference", for measured load time, per-image generation time and VRAM.
