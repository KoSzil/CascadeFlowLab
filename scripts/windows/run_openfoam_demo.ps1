param([switch]$SkipBuild)

. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root

Assert-DockerReady
Start-CascadeDatabase

if (-not $SkipBuild) {
    Write-Host "Building Ubuntu 24.04 + OpenFOAM Foundation v14 image..."
    docker compose --profile openfoam build openfoam-demo
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM 14 image build failed." }
}

Write-Host "Checking OpenFOAM + PostgreSQL + tiny LLM inside the OpenFOAM image..."
docker compose --profile openfoam run --rm --no-deps openfoam-demo python scripts/preload_llm.py
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Tiny LLM could not be loaded inside the OpenFOAM image." }

docker compose --profile openfoam run --rm --no-deps openfoam-demo cascadeflow doctor --config configs/openfoam_v14.yaml --database --llm --openfoam
if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM runtime doctor failed." }

Write-Host "Running one real CFD/reference smoke case..."
docker compose --profile openfoam run --rm --no-deps openfoam-demo python scripts/openfoam_smoke.py
if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM smoke simulation failed. Inspect outputs\openfoam_smoke." }

Write-Host "Running staged OpenFOAM campaign..."
docker compose --profile openfoam run --rm --no-deps openfoam-demo cascadeflow run --config configs/openfoam_v14.yaml
if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM campaign failed." }

Write-Host "OpenFOAM demo finished. Artifacts: outputs\channel_openfoam_v14" -ForegroundColor Green
