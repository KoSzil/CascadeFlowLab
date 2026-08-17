. (Join-Path $PSScriptRoot "common.ps1")
$Root = Get-CascadeRoot
Set-Location $Root
Assert-DockerReady
docker compose --profile demo --profile notebook --profile openfoam down
