#!/usr/bin/env pwsh

$PidFile = Join-Path "blockchain_worker_logs" "blockchain_worker_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No blockchain background workers are running."
    exit 0
}

$PidPayload = Get-Content -Raw $PidFile | ConvertFrom-Json
$Pids = @($PidPayload.job, $PidPayload.event, $PidPayload.reconcile) |
    Where-Object { $_ -and $_ -gt 0 } |
    Select-Object -Unique

foreach ($ProcessId in $Pids) {
    $Process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if ($Process) {
        Write-Host "Stopping PID ${ProcessId}: $($Process.ProcessName)"
        Stop-Process -Id $ProcessId -Force
    }
}

Remove-Item $PidFile -Force
Write-Host "Blockchain background workers stopped."
