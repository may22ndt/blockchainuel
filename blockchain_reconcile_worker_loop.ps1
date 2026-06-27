#!/usr/bin/env pwsh

$ProjectDir = Join-Path $PSScriptRoot "TraceMed\tracemed_backend"
$PythonExe = Join-Path $ProjectDir "venv\Scripts\python.exe"
$LogDir = Join-Path $PSScriptRoot "blockchain_worker_logs"
$LogFile = Join-Path $LogDir "blockchain_reconcile.log"

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Set-Location $ProjectDir

function Write-WorkerResult {
    param ([object[]]$Output, [int]$ExitCode)
    $text = ($Output | Out-String).Trim()
    if ($ExitCode -eq 0 -and [string]::IsNullOrWhiteSpace($text)) {
        return
    }
    $level = if ($ExitCode -eq 0) { "INFO" } else { "ERROR" }
    "[$(Get-Date -Format s)] $level reconcile worker" | Tee-Object -FilePath $LogFile -Append
    if (-not [string]::IsNullOrWhiteSpace($text)) {
        $text | Tee-Object -FilePath $LogFile -Append
    }
}

while ($true) {
    $output = & $PythonExe manage.py reconcile_blockchain_events --limit 1000 --quiet-if-idle 2>&1
    Write-WorkerResult -Output $output -ExitCode $LASTEXITCODE
    Start-Sleep -Seconds 30
}
