# Sets up the local Leffa try-on worker: Python venv with CUDA PyTorch, worker packages, and model weights
# (~15 GB from huggingface.co/franciszzj/Leffa, MIT licence). Requires an NVIDIA GPU (8 GB VRAM tested).
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$w = Join-Path $root 'ai_worker'
$py = Join-Path $w '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { python -m venv (Join-Path $w '.venv') }
& $py -m pip install --upgrade pip | Out-Null
& $py -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
& $py -m pip install -r (Join-Path $w 'requirements.txt')
& $py -c "import torch; print('CUDA available:', torch.cuda.is_available())"
& (Join-Path $PSScriptRoot 'download-models.ps1')
