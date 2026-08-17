. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root

Assert-DockerReady
Start-CascadeDatabase

docker compose --profile demo build demo
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Demo image build failed." }

docker compose --profile demo run --rm --no-deps demo cascadeflow doctor --config configs/demo.yaml --database --llm
if ($LASTEXITCODE -ne 0) { Fail-Cascade "PostgreSQL/LLM doctor failed." }

docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo.yaml
if ($LASTEXITCODE -ne 0) { Fail-Cascade "Demo campaign failed." }

Write-Host "Demo finished. Artifacts: outputs\channel_demo" -ForegroundColor Green
Write-Host "Resume the stored population with:"
Write-Host "  docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo.yaml --resume"
