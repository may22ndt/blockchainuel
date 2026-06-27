#!/usr/bin/env pwsh

$ProjectDir = Join-Path $PSScriptRoot "TraceMed\tracemed_backend"
$PythonExe = Join-Path $ProjectDir "venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

$LogDir = "blockchain_worker_logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$JobOut = Join-Path $LogDir "blockchain_jobs.out.log"
$JobErr = Join-Path $LogDir "blockchain_jobs.err.log"
$EventOut = Join-Path $LogDir "blockchain_events.out.log"
$EventErr = Join-Path $LogDir "blockchain_events.err.log"
$ReconcileOut = Join-Path $LogDir "blockchain_reconcile.out.log"
$ReconcileErr = Join-Path $LogDir "blockchain_reconcile.err.log"
$PidFile = Join-Path $LogDir "blockchain_worker_pids.json"
$RootDir = Get-Location

$PowerShellExe = "powershell.exe"
$JobLoopFile = ".\blockchain_job_worker_loop.ps1"
$EventLoopFile = ".\blockchain_event_worker_loop.ps1"
$ReconcileLoopFile = ".\blockchain_reconcile_worker_loop.ps1"

$JobProcess = Start-Process `
    -FilePath $PowerShellExe `
    -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $JobLoopFile) `
    -WorkingDirectory $RootDir `
    -RedirectStandardOutput $JobOut `
    -RedirectStandardError $JobErr `
    -PassThru

$EventProcess = Start-Process `
    -FilePath $PowerShellExe `
    -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $EventLoopFile) `
    -WorkingDirectory $RootDir `
    -RedirectStandardOutput $EventOut `
    -RedirectStandardError $EventErr `
    -PassThru

$ReconcileProcess = Start-Process `
    -FilePath $PowerShellExe `
    -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $ReconcileLoopFile) `
    -WorkingDirectory $RootDir `
    -RedirectStandardOutput $ReconcileOut `
    -RedirectStandardError $ReconcileErr `
    -PassThru

@{
    job = $JobProcess.Id
    event = $EventProcess.Id
    reconcile = $ReconcileProcess.Id
} | ConvertTo-Json | Set-Content -Path $PidFile

Write-Host "Blockchain background workers started."
Write-Host "Job worker logs:        $JobOut"
Write-Host "Event worker logs:      $EventOut"
Write-Host "Reconcile worker logs:  $ReconcileOut"
Write-Host "PID file:               $PidFile"
