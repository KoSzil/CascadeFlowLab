param(
    [switch]$SkipModelDownload,
    [switch]$RunDemo
)

. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root

Write-Host "CascadeFlowLab DEMO setup (Docker-first)" -ForegroundColor Cyan
Write-Host "Repository: $Root"
Write-Host "No local Python, venv, Activate.ps1, or OpenFOAM installation is required for this demo path."

Assert-File (Join-Path $Root "docker-compose.yml")
Assert-File (Join-Path $Root "configs\demo.yaml")
Assert-DockerReady

Write-Host "[1/5] PostgreSQL"
Start-CascadeDatabase

Write-Host "[2/5] Building Python + Jupyter + tiny-LLM demo image..."
docker compose --profile demo build demo
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Demo image build failed." }

if (-not $SkipModelDownload) {
    Write-Host "[3/5] Downloading/caching HuggingFaceTB/SmolLM2-135M-Instruct..."
    docker compose --profile demo run --rm --no-deps demo python scripts/preload_llm.py
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "Tiny LLM download/load failed." }
} else {
    Write-Host "[3/5] Tiny LLM pre-download skipped; first full run will download it."
}

Write-Host "[4/5] Runtime doctor: PostgreSQL + tiny LLM..."
if ($SkipModelDownload) {
    docker compose --profile demo run --rm --no-deps demo cascadeflow doctor --config configs/demo.yaml --database
} else {
    docker compose --profile demo run --rm --no-deps demo cascadeflow doctor --config configs/demo.yaml --database --llm
}
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Demo runtime doctor failed." }

Write-Host "[5/5] Fast all-feature integration run (FD + surrogate + LLM + PostgreSQL)..."
if ($SkipModelDownload) {
    Write-Host "Skipping the LLM integration smoke because -SkipModelDownload was requested. Running core smoke instead."
    docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/smoke.yaml
} else {
    docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo_smoke.yaml
}
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Integration smoke campaign failed." }

Write-Host ""
Write-Host "DEMO ENVIRONMENT READY" -ForegroundColor Green
Write-Host "Full FD + surrogate + tiny LLM + PostgreSQL demo:"
Write-Host "  .\scripts\windows\run_demo.cmd"
Write-Host "Containerized Jupyter:"
Write-Host "  .\scripts\windows\start_notebook.cmd"
Write-Host "OpenFOAM 14 CFD demo (separate larger image):"
Write-Host "  .\scripts\windows\run_openfoam_demo.cmd"

if ($RunDemo) {
    & (Join-Path $PSScriptRoot "run_demo.ps1")
}
