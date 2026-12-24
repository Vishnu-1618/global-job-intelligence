param(
    [int]$Limit = 150,
    [int]$MaxRetries = 2
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendDir = Join-Path $RepoRoot "backend"
$LogDir = Join-Path $BackendDir "logs"
$LogFile = Join-Path $LogDir "naps_sync.log"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Write-SafeLog([string]$Level, [string]$Message) {
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Add-Content -Path $LogFile -Value "[$ts] [$Level] $Message"
}

$backendUrl = $env:BACKEND_URL
if (-not $backendUrl) { $backendUrl = [Environment]::GetEnvironmentVariable("BACKEND_URL", "User") }
$ingestSecret = $env:INGEST_SECRET
if (-not $ingestSecret) { $ingestSecret = [Environment]::GetEnvironmentVariable("INGEST_SECRET", "User") }

if (-not $backendUrl -or -not $ingestSecret) {
    Write-SafeLog "ERROR" "Missing BACKEND_URL or INGEST_SECRET in User/Process environment."
    Write-Host "ERROR: Missing BACKEND_URL or INGEST_SECRET. Run scripts\setup_naps_scheduler.ps1 first." -ForegroundColor Red
    exit 2
}

$env:BACKEND_URL = $backendUrl.TrimEnd('/')
$env:INGEST_SECRET = $ingestSecret

Write-SafeLog "INFO" "Starting NAPS IT-ITeS sync (limit=$Limit)"
Push-Location $BackendDir
try {
    $attempt = 0
    $exitCode = 1
    while ($attempt -lt $MaxRetries) {
        $attempt++
        $output = & python -m scripts.sync_naps_worker --limit $Limit 2>&1
        $exitCode = $LASTEXITCODE
        # Never log secrets; worker prints only safe batch counts and status codes
        foreach ($line in $output) {
            Write-SafeLog "OUT" "$line"
        }
        if ($exitCode -eq 0) {
            Write-SafeLog "SUCCESS" "NAPS sync completed cleanly on attempt $attempt."
            Write-Host "SUCCESS: NAPS sync completed on attempt $attempt." -ForegroundColor Green
            exit 0
        }
        Write-SafeLog "WARN" "NAPS sync attempt $attempt failed with exit code $exitCode."
        if ($attempt -lt $MaxRetries) { Start-Sleep -Seconds 15 }
    }
    Write-SafeLog "ERROR" "NAPS sync failed after $MaxRetries attempts (exit=$exitCode)."
    Write-Host "ERROR: NAPS sync failed after $MaxRetries attempts. Check $LogFile" -ForegroundColor Red
    exit $exitCode
} finally {
    Pop-Location
    $env:INGEST_SECRET = $null
    $ingestSecret = $null
}
