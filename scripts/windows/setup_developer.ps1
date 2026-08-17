param(
    [switch]$RecreateVenv,
    [switch]$SkipModelDownload,
    [switch]$SkipOpenFOAM
)

. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root
$Venv = Join-Path $Root ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"

Write-Host "CascadeFlowLab DEVELOPER setup" -ForegroundColor Cyan
Write-Host "Repository: $Root"
Write-Host "The virtual environment is NEVER activated; its python.exe is called explicitly."

Assert-Command "py" "Install Python 3.11 or 3.12 from python.org with the Python Launcher enabled."
Assert-DockerReady

if ($RecreateVenv -and (Test-Path $Venv)) {
    Write-Host "Removing existing .venv..."
    Remove-Item -Recurse -Force $Venv
}

if (-not (Test-Path $Python)) {
    Write-Host "[1/8] Creating .venv..."
    # Prefer the same Python generation as the Docker demo, then 3.12, then launcher default.
    py -3.11 -c "import sys" *> $null
    if ($LASTEXITCODE -eq 0) {
        py -3.11 -m venv .venv
    } else {
        py -3.12 -c "import sys" *> $null
        if ($LASTEXITCODE -eq 0) {
            py -3.12 -m venv .venv
        } else {
            py -m venv .venv
        }
    }
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $Python)) { Fail-Cascade "Could not create .venv." }
} else {
    Write-Host "[1/8] Existing .venv found. Use -RecreateVenv for a clean rebuild."
}

Write-Host "Developer Python:"
& $Python --version
if ($LASTEXITCODE -ne 0) { Fail-Cascade "The .venv Python executable is not usable." }

Write-Host "[2/8] Installing developer dependencies..."
& $Python -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { Fail-Cascade "pip upgrade failed." }
& $Python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Fail-Cascade "requirements.txt installation failed." }
& $Python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { Fail-Cascade "requirements-dev.txt installation failed." }
& $Python -m pip install --no-deps --no-build-isolation -e .
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Editable CascadeFlowLab installation failed." }

Write-Host "[3/8] Registering Jupyter kernel..."
& $Python -m ipykernel install --user --name cascadeflow-dev --display-name "Python (CascadeFlowLab dev)"
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Jupyter kernel registration failed." }

Write-Host "[4/8] Starting PostgreSQL..."
Start-CascadeDatabase
$DbPort = Get-CascadePublishedPort "db" 5432
if (-not $DbPort) { $DbPort = "5432" }
$env:CASCADEFLOW_DATABASE_URL = "postgresql://cascadeflow:cascadeflow@localhost:$DbPort/cascadeflow"
Write-Host "Developer DB URL: $env:CASCADEFLOW_DATABASE_URL"

if (-not $SkipModelDownload) {
    Write-Host "[5/8] Downloading/loading the tiny LLM locally..."
    & $Python scripts/preload_llm.py
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "Tiny LLM setup failed." }
} else {
    Write-Host "[5/8] Tiny LLM pre-download skipped."
}

Write-Host "[6/8] Runtime doctor..."
$DoctorArgs = @("-m", "cascadeflow.cli", "doctor", "--config", "configs/demo_postgres_llm.yaml", "--database")
if (-not $SkipModelDownload) { $DoctorArgs += "--llm" }
& $Python @DoctorArgs
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Developer runtime doctor failed." }

Write-Host "[7/8] Unit tests + deterministic smoke + PostgreSQL/LLM integration smoke..."
& $Python -m pytest -q
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Tests failed." }
& $Python -m cascadeflow.cli run --config configs/smoke.yaml
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Core smoke campaign failed." }
if (-not $SkipModelDownload) {
    & $Python -m cascadeflow.cli run --config configs/demo_smoke.yaml
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "PostgreSQL/LLM integration smoke failed." }
}

Write-Host "[8/8] OpenFOAM 14 Docker runtime..."
if (-not $SkipOpenFOAM) {
    docker compose --profile openfoam build openfoam-demo
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM image build failed." }
    docker compose --profile openfoam run --rm --no-deps openfoam-demo cascadeflow doctor --openfoam
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM doctor failed." }
    docker compose --profile openfoam run --rm --no-deps openfoam-demo python scripts/openfoam_smoke.py
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "OpenFOAM smoke case failed." }
} else {
    Write-Host "OpenFOAM image build/smoke skipped by request."
}

Write-Host ""
Write-Host "DEVELOPER ENVIRONMENT READY" -ForegroundColor Green
Write-Host "Do not run Activate.ps1. Use:"
Write-Host "  .\.venv\Scripts\python.exe -m pytest -q"
Write-Host "  .\.venv\Scripts\python.exe -m jupyter lab"
Write-Host "Jupyter kernel: Python (CascadeFlowLab dev)"
