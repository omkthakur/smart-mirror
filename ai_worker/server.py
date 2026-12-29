"""Smart Mirror local GPU inference worker – Leffa virtual try-on (MIT licence, franciszzj/Leffa).

Runs as a separate process with its own Python environment (PyTorch + CUDA) so the main backend stays light.
Protocol (consumed by backend/app/ai/http_worker.py):

    GET  /health -> {"ready", "loading", "model", "device", "vram_gb", "error", "licence", ...}
    POST /tryon  multipart: person, garment (images), category (upper_body|lower_body|dresses), steps, seed,
                 fast (1 = reuse the garment features across denoising steps, Leffa's ref_acceleration),
                 preserve (1 = keep the customer's body outline, face and background; see preserve.py)
                 -> image/png (header X-Inference-Seconds)

Leffa ships two try-on checkpoints: VITON-HD (upper-body garments) and DressCode (upper, lower, dresses).
Only one model is resident on the 8 GB GPU at a time; the other waits in system RAM and is swapped on demand.
"""
from __future__ import annotations

import gc
import io
import logging
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
LEFFA_SRC = Path(os.environ.get("LEFFA_SRC", HERE / "vendor" / "Leffa-main"))
CKPT = Path(os.environ.get("LEFFA_CKPT", HERE / "models" / "leffa"))
sys.path.insert(0, str(LEFFA_SRC))
sys.path.insert(0, str(LEFFA_SRC / "3rdparty"))  # vendored detectron2 / densepose / SCHP
sys.path.insert(0, str(HERE))
import preserve as preserve_body  # noqa: E402

W, H = 768, 1024
log = logging.getLogger("leffa_worker")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class LeffaService:
    def __init__(self) -> None:
        self.ready = False
        self.loading = False
        self.error: str | None = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.models: dict[str, object] = {}  # name -> LeffaInference
        self.on_gpu: str | None = None
        self.gpu_lock = threading.Lock()
        self.stats = {"runs": 0, "last_seconds": None}

    # ------------------------------------------------------------------ loading
    def _build(self, ckpt_name: str):
        from leffa.inference import LeffaInference
        from leffa.model import LeffaModel

        path = CKPT / ckpt_name
        if not path.is_file():
            raise FileNotFoundError(f"Missing checkpoint {path}")
        t0 = time.perf_counter()
        # Build directly in fp16 (halves RAM), then stream the fp32 checkpoint in via mmap.
        prev = torch.get_default_dtype()
        torch.set_default_dtype(torch.float16)
        try:
            model = LeffaModel(pretrained_model_name_or_path=str(CKPT / "stable-diffusion-inpainting"), pretrained_model="", dtype="float16")
        finally:
            torch.set_default_dtype(prev)
        try:
            state = torch.load(path, map_location="cpu", mmap=True, weights_only=True)
        except Exception:  # noqa: BLE001 – legacy (non-zip) checkpoints cannot be memory-mapped
            state = torch.load(path, map_location="cpu", weights_only=True)
        missing, unexpected = model.load_state_dict(state, strict=False)
        del state
        gc.collect()
        if missing or unexpected:
            log.warning("%s: %d missing / %d unexpected keys", ckpt_name, len(missing), len(unexpected))
        model.half()
        # LeffaInference moves the model to CUDA; we immediately park it on the CPU and swap on demand.
        inf = LeffaInference(model=model)
        log.info("loaded %s in %.1fs", ckpt_name, time.perf_counter() - t0)
        return inf

    def _park_all(self) -> None:
        for name, inf in self.models.items():
            if self.on_gpu == name:
                inf.model.to("cpu")  # type: ignore[attr-defined]
        self.on_gpu = None
        gc.collect()
        if self.device == "cuda":
            torch.cuda.empty_cache()

    def _activate(self, name: str):
        if name not in self.models:
            self._park_all()
            self.models[name] = self._build("virtual_tryon.pth" if name == "hd" else "virtual_tryon_dc.pth")
            self.on_gpu = name
        elif self.on_gpu != name:
            self._park_all()
            inf = self.models[name]
            inf.model.to(self.device)  # type: ignore[attr-defined]
            self.on_gpu = name
        return self.models[name]

    def load(self) -> None:
        self.loading = True
        try:
            from leffa_utils.densepose_predictor import DensePosePredictor
            from preprocess.humanparsing.run_parsing import Parsing
            from preprocess.openpose.run_openpose import OpenPose

            cwd = os.getcwd()
            os.chdir(LEFFA_SRC)  # some Leffa modules resolve relative paths
            try:
                self.densepose = DensePosePredictor(
                    config_path=str(CKPT / "densepose" / "densepose_rcnn_R_50_FPN_s1x.yaml"),
                    weights_path=str(CKPT / "densepose" / "model_final_162be9.pkl"),
                )
                self.parsing = Parsing(atr_path=str(CKPT / "humanparsing" / "parsing_atr.onnx"), lip_path=str(CKPT / "humanparsing" / "parsing_lip.onnx"))
                self.openpose = OpenPose(body_model_path=str(CKPT / "openpose" / "body_pose_model.pth"))
            finally:
                os.chdir(cwd)
            with self.gpu_lock:
                self._activate("hd")
            self.ready = True
        except Exception as e:  # noqa: BLE001
            log.exception("model load failed")
            self.error = f"{type(e).__name__}: {e}"
        finally:
            self.loading = False

    # ------------------------------------------------------------------ inference
    def tryon(self, person: Image.Image, garment: Image.Image, category: str, steps: int, seed: int,
              fast: bool = True, preserve: bool = True) -> tuple[Image.Image, dict]:
        from leffa.transform import LeffaTransform
        from leffa_utils.utils import get_agnostic_mask_dc, get_agnostic_mask_hd, resize_and_center

        person, box = fit_to_canvas(person)
        garment_c = resize_and_center(garment, W, H)
        model_type = "hd" if category == "upper_body" else "dc"
        t0 = time.perf_counter()
        with self.gpu_lock:
            parse, _ = self.parsing(person.resize((384, 512)))
            keypoints = self.openpose(person.resize((384, 512)))
            if model_type == "hd":
                mask = get_agnostic_mask_hd(parse, keypoints, category)
            else:
                mask = get_agnostic_mask_dc(parse, keypoints, category)
            mask = mask.resize((W, H))
            if preserve:
                # do not let the model paint a body wider than the customer's own outline; see preserve.py
                mask = preserve_body.tighten_mask(mask, parse, category)
            arr = np.array(person)
            if model_type == "hd":
                densepose = Image.fromarray(self.densepose.predict_seg(arr)[:, :, ::-1])
            else:
                iuv = self.densepose.predict_iuv(arr)
                densepose = Image.fromarray(np.concatenate([iuv[:, :, 0:1]] * 3, axis=-1))
            t_pre = time.perf_counter() - t0
            inf = self._activate(model_type)
            data = LeffaTransform()({"src_image": [person], "ref_image": [garment_c], "mask": [mask], "densepose": [densepose]})
            out = inf(data, ref_acceleration=fast, num_inference_steps=steps, guidance_scale=2.5, seed=seed, repaint=False)
            if self.device == "cuda":
                torch.cuda.synchronize()
            gen = out["generated_image"][0]
            if preserve:
                # copy every pixel outside the repaint area back from the original photo; see preserve.py
                gen = preserve_body.composite(person, gen, mask)
        gen = gen.crop(box)
        total = time.perf_counter() - t0
        self.stats = {"runs": self.stats["runs"] + 1, "last_seconds": round(total, 2)}
        meta = {"model": f"Leffa {'VITON-HD' if model_type == 'hd' else 'DressCode'}", "preprocess_seconds": round(t_pre, 2),
                "inference_seconds": round(total, 2), "steps": steps, "fast": fast, "preserve_body": preserve}
        return gen, meta


def fit_to_canvas(img: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Letterbox the person into Leffa's 768x1024 canvas; return the box of the real photo for cropping back."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    s = min(W / img.width, H / img.height)
    nw, nh = round(img.width * s), round(img.height * s)
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    left, top = (W - nw) // 2, (H - nh) // 2
    canvas.paste(img.resize((nw, nh), Image.LANCZOS), (left, top))
    return canvas, (left, top, left + nw, top + nh)


service = LeffaService()
app = FastAPI(title="Smart Mirror Leffa worker")


@app.on_event("startup")
def _startup() -> None:
    threading.Thread(target=service.load, name="leffa-load", daemon=True).start()


@app.get("/health")
def health():
    info = {
        "ready": service.ready, "loading": service.loading, "error": service.error,
        "model": "Leffa virtual try-on (VITON-HD + DressCode)", "licence": "MIT",
        "device": torch.cuda.get_device_name(0) if service.device == "cuda" else "CPU",
        "resident_model": service.on_gpu, **service.stats,
    }
    if service.device == "cuda":
        info["vram_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1)
    return info


@app.post("/tryon")
async def tryon(person: UploadFile = File(...), garment: UploadFile = File(...), category: str = Form("upper_body"),
                steps: int = Form(15), seed: int = Form(42), fast: int = Form(1),
                preserve: int = Form(1)):
    if not service.ready:
        raise HTTPException(503, service.error or "Model is still loading")
    if category not in ("upper_body", "lower_body", "dresses"):
        raise HTTPException(422, "category must be upper_body, lower_body or dresses")
    try:
        p = Image.open(io.BytesIO(await person.read())).convert("RGB")
        g = Image.open(io.BytesIO(await garment.read())).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(422, f"Unreadable image: {e}") from e
    steps = max(10, min(int(steps), 60))
    import anyio

    try:
        img, meta = await anyio.to_thread.run_sync(service.tryon, p, g, category, steps, seed, bool(fast), bool(preserve))
    except torch.cuda.OutOfMemoryError as e:
        torch.cuda.empty_cache()
        raise HTTPException(507, "GPU out of memory during generation") from e
    except Exception as e:  # noqa: BLE001
        log.exception("tryon failed")
        raise HTTPException(500, f"{type(e).__name__}: {e}") from e
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png",
                    headers={"X-Inference-Seconds": str(meta["inference_seconds"]), "X-Model": meta["model"]})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.environ.get("WORKER_HOST", "127.0.0.1"), port=int(os.environ.get("WORKER_PORT", "8100")))
