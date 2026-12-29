# Downloads the Leffa checkpoints (MIT) needed by ai_worker. Resumable: re-run after an interruption.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$m = Join-Path $root 'ai_worker\models\leffa'
$base = 'https://huggingface.co/franciszzj/Leffa/resolve/main'
$files = @(
    'stable-diffusion-inpainting/scheduler/scheduler_config.json',
    'stable-diffusion-inpainting/unet/config.json',
    'stable-diffusion-inpainting/vae/config.json',
    'densepose/Base-DensePose-RCNN-FPN.yaml',
    'densepose/densepose_rcnn_R_50_FPN_s1x.yaml',
    'densepose/model_final_162be9.pkl',
    'humanparsing/parsing_atr.onnx',
    'humanparsing/parsing_lip.onnx',
    'openpose/body_pose_model.pth',
    'virtual_tryon.pth',
    'virtual_tryon_dc.pth'
)
foreach ($f in $files) {
    $dest = Join-Path $m $f
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Write-Host "-> $f"
    curl.exe -L --fail --retry 5 -C - -o $dest "$base/$f"
    if ($LASTEXITCODE -ne 0) { throw "Download failed: $f" }
}
Write-Host 'All model files present.' -ForegroundColor Green
