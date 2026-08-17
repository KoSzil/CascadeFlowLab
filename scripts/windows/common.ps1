Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-CascadeRoot {
    return (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
}

function Fail-Cascade([string]$Message) {
    Write-Host "ERROR: $Message" -ForegroundColor Red
    exit 1
}

function Assert-Command([string]$Name, [string]$Hint = "") {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        if ($Hint) { Fail-Cascade "'$Name' was not found. $Hint" }
        Fail-Cascade "'$Name' was not found on PATH."
    }
}

function Assert-DockerReady {
    Assert-Command "docker" "Install/start Docker Desktop, then reopen the terminal."
    Write-Host "Checking Docker engine..."
    docker version | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Fail-Cascade "Docker CLI exists, but the Docker engine is unavailable. Start Docker Desktop and wait until it reports that the engine is running."
    }
    docker compose version | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Fail-Cascade "Docker Compose v2 is required. Update Docker Desktop."
    }
}

function Start-CascadeDatabase {
    Write-Host "Starting PostgreSQL container..."
    docker compose up -d db
    if ($LASTEXITCODE -ne 0) { Fail-Cascade "Could not start the PostgreSQL service." }

    $DbId = (docker compose ps -q db).Trim()
    if (-not $DbId) { Fail-Cascade "PostgreSQL container was not created." }

    Write-Host "Waiting for PostgreSQL health check..."
    $Healthy = $false
    for ($i = 0; $i -lt 90; $i++) {
        $Status = (docker inspect --format '{{.State.Health.Status}}' $DbId 2>$null).Trim()
        if ($Status -eq "healthy") {
            $Healthy = $true
            break
        }
        if ($Status -eq "unhealthy") {
            docker compose logs db | Out-Host
            Fail-Cascade "PostgreSQL became unhealthy."
        }
        Start-Sleep -Seconds 1
    }
    if (-not $Healthy) {
        docker compose logs db | Out-Host
        Fail-Cascade "PostgreSQL did not become healthy within 90 seconds."
    }
    Write-Host "PostgreSQL: healthy" -ForegroundColor Green
}


function Get-CascadePublishedPort([string]$Service, [int]$ContainerPort) {
    $Mapping = (docker compose port $Service $ContainerPort 2>$null).Trim()
    if (-not $Mapping) { return $null }
    if ($Mapping -match ':(\d+)$') { return $Matches[1] }
    return $null
}

function Assert-File([string]$Path) {
    if (-not (Test-Path $Path)) { Fail-Cascade "Required project file is missing: $Path" }
}
