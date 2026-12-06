# Neuro Resonence AI + Neuro AI Assistant Integrated Shutdown Script
$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $repoRoot "dashboard\.integrated_pids.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "No integrated PID file found at $pidFile. Nothing to stop."
    exit 0
}

$pids = Get-Content -Path $pidFile -Raw | ConvertFrom-Json
foreach ($prop in @("frontend_pid", "assistant_backend_pid", "main_backend_pid")) {
    $procId = $pids.$prop
    if ($procId) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $prop (PID $procId)."
        }
    }
}

Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
Write-Host "Integrated shutdown complete."
