#!/usr/bin/env pwsh

$ProjectDir = Join-Path $PSScriptRoot "TraceMed\tracemed_backend"
$PythonExe = Join-Path $ProjectDir "venv\Scripts\python.exe"
$LogDir = Join-Path $PSScriptRoot "blockchain_worker_logs"
$LogFile = Join-Path $LogDir "blockchain_all_worker.log"

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Set-Location $ProjectDir

function Write-WorkerResult {
    param (
        [string]$Step,
        [object[]]$Output,
        [int]$ExitCode
    )

    $text = ($Output | Out-String).Trim()
    if ($ExitCode -eq 0 -and [string]::IsNullOrWhiteSpace($text)) {
        return
    }

    $level = if ($ExitCode -eq 0) { "INFO" } else { "ERROR" }
    $entry = "[$(Get-Date -Format s)] $level $Step"
    $entry | Tee-Object -FilePath $LogFile -Append
    if (-not [string]::IsNullOrWhiteSpace($text)) {
        $text | Tee-Object -FilePath $LogFile -Append
    }
}

Write-Host "TraceMed blockchain worker is running."
Write-Host "Keep this window open. Close it to stop the worker."
Write-Host "Log file: $LogFile"
Write-Host "Idle cycles are hidden; output appears only when data changes or errors occur."

while ($true) {
    $jobOutput = & $PythonExe manage.py process_blockchain_jobs --once --limit 20 --quiet-if-idle 2>&1
    Write-WorkerResult -Step "processing pending blockchain jobs" -Output $jobOutput -ExitCode $LASTEXITCODE

    $eventOutput = & $PythonExe manage.py sync_blockchain_events --max-chunks 100 --quiet-if-idle 2>&1
    Write-WorkerResult -Step "syncing blockchain events" -Output $eventOutput -ExitCode $LASTEXITCODE

    $reconcileOutput = & $PythonExe manage.py reconcile_blockchain_events --limit 1000 --quiet-if-idle 2>&1
    Write-WorkerResult -Step "reconciling medicine state from events" -Output $reconcileOutput -ExitCode $LASTEXITCODE

    Start-Sleep -Seconds 15
}
