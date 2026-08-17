. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root

Assert-DockerReady
Start-CascadeDatabase

docker compose --profile notebook build notebook
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Notebook image build failed." }

docker compose --profile notebook up -d --no-deps notebook
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Could not start Jupyter container." }

$Port = Get-CascadePublishedPort "notebook" 8888
if (-not $Port) { $Port = "8888" }
Write-Host "Jupyter is running in Docker." -ForegroundColor Green
Write-Host "Open: http://localhost:$Port/lab/tree/notebooks/1_demo_environment_check.ipynb"
Write-Host "Then: http://localhost:$Port/lab/tree/notebooks/2_demo_parameters_and_visualizations.ipynb"
Write-Host "Stop it with: .\scripts\windows\stop_services.cmd"
