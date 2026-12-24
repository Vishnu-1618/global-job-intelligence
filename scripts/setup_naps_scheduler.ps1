param(
    [string]$BackendUrl = "https://global-job-intelligence-api.onrender.com",
    [int]$Limit = 150,
    [string]$TaskName = "GlobalJobIQ-NAPS-Sync",
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$RunnerScript = Join-Path $PSScriptRoot "run_naps_sync.ps1"

Write-Host "=== GlobalJobIQ NAPS India-IP Sync Setup ===" -ForegroundColor Cyan

# 1. Validate Python
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "ERROR: Python not found in PATH. Install Python 3.11+ and retry." -ForegroundColor Red
    exit 1
}
$pyVer = & python --version
Write-Host "[OK] Python found: $pyVer" -ForegroundColor Green

# 2. Validate required worker packages
$depsOk = & python -c "import httpx, pydantic, pydantic_settings, sqlalchemy; print('OK')" 2>$null
if ($depsOk -ne "OK") {
    Write-Host "[INFO] Installing minimal worker dependencies..." -ForegroundColor Yellow
    & python -m pip install --quiet httpx pydantic pydantic-settings sqlalchemy
}
Write-Host "[OK] Python worker dependencies ready." -ForegroundColor Green

# 3. Validate India-IP NAPS API reachability
try {
    $napsResp = Invoke-WebRequest -Uri "https://api.apprenticeshipindia.gov.in/opportunities/search?page=1&page_size=1&sector_id=5c4065aec8eeab70b57e8495" -Headers @{ "User-Agent" = "GlobalJobIntelligence/1.0" } -UseBasicParsing -TimeoutSec 15
    $napsJson = $napsResp.Content | ConvertFrom-Json
    $total = $napsJson.meta.total
    Write-Host "[OK] NAPS API reachable (HTTP $($napsResp.StatusCode), $total IT-ITeS listings)." -ForegroundColor Green
} catch {
    Write-Host "[WARN] NAPS API probe failed: $($_.Exception.Message) (expected HTTP 200 from an India IP)." -ForegroundColor Yellow
}

# 4. Validate Backend health
try {
    $health = Invoke-WebRequest -Uri "$($BackendUrl.TrimEnd('/'))/api/v1/health" -UseBasicParsing -TimeoutSec 20
    Write-Host "[OK] Backend reachable: HTTP $($health.StatusCode)" -ForegroundColor Green
} catch {
    Write-Host "[WARN] Backend health check failed: $($_.Exception.Message)" -ForegroundColor Yellow
}

if ($CheckOnly) {
    Write-Host "[OK] CheckOnly completed. No secrets changed and no scheduled task registered." -ForegroundColor Cyan
    exit 0
}

# 5. Store BACKEND_URL and INGEST_SECRET securely in User environment variables (never printed)
[Environment]::SetEnvironmentVariable("BACKEND_URL", $BackendUrl.TrimEnd('/'), "User")
$existingSecret = [Environment]::GetEnvironmentVariable("INGEST_SECRET", "User")
if (-not $existingSecret) {
    $sec = Read-Host -Prompt "Enter your INGEST_SECRET (same value saved in Render; input is hidden)" -AsSecureString
    $ptr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try {
        $plain = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        if (-not $plain -or $plain.Length -lt 16) {
            Write-Host "ERROR: INGEST_SECRET must be at least 16 characters." -ForegroundColor Red
            exit 1
        }
        [Environment]::SetEnvironmentVariable("INGEST_SECRET", $plain, "User")
        Write-Host "[OK] INGEST_SECRET saved to Windows User environment (not logged or printed)." -ForegroundColor Green
    } finally {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        $plain = $null
    }
} else {
    Write-Host "[OK] Existing INGEST_SECRET found in Windows User environment (kept unchanged)." -ForegroundColor Green
}

# 6. Register/update twice-daily Windows Scheduled Task (09:00 and 21:00) idempotently (hidden, no duplicates, safe timeout)
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -NonInteractive -ExecutionPolicy Bypass -File `"$RunnerScript`" -Limit $Limit"
$t1 = New-ScheduledTaskTrigger -Daily -At 9:00AM
$t2 = New-ScheduledTaskTrigger -Daily -At 9:00PM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15)

$existingTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existingTask) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "[INFO] Replacing existing scheduled task '$TaskName' (no duplicates)." -ForegroundColor Yellow
}

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($t1, $t2) -Settings $settings -Description "Twice-daily India-IP sync for ApprenticeshipIndia (NAPS IT-ITeS) into GlobalJobIQ" | Out-Null
Write-Host "[OK] Scheduled task '$TaskName' registered (daily at 09:00 and 21:00)." -ForegroundColor Green
Write-Host "Logs will be written to: $(Join-Path $RepoRoot 'backend\logs\naps_sync.log')" -ForegroundColor Cyan
Write-Host "Run an authenticated test sync now with: powershell -File `"$RunnerScript`"" -ForegroundColor Cyan
