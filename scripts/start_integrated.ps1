# Neuro Resonence AI + Neuro AI Assistant Integrated Startup Script
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$mainBackendDir = Join-Path $repoRoot "dashboard\backend"
$assistantBackendDir = Join-Path $repoRoot "dashboard\assistant_backend"
$frontendDir = Join-Path $repoRoot "dashboard\frontend"
$pidFile = Join-Path $repoRoot "dashboard\.integrated_pids.json"

$mainPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
$assistantPython = "D:\Project\NRAI-Chat-Bot\Neuro-AI-Assistant\backend\.venv\Scripts\python.exe"

if (-not (Test-Path $mainPython)) {
    throw "Main application Python virtual environment not found at $mainPython"
}
if (-not (Test-Path $assistantPython)) {
    throw "Assistant Python virtual environment not found at $assistantPython"
}

$ports = @(8000, 8001, 3000)
foreach ($port in $ports) {
    $inUse = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($inUse) {
        throw "Port $port is already in use (PID $($inUse[0].OwningProcess)). Stop it or free the port before launching."
    }
}

Write-Host "Starting Main Application Backend on http://127.0.0.1:8000 ..."
$pMainBackend = Start-Process -FilePath $mainPython -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $mainBackendDir -PassThru

Write-Host "Starting Neuro AI Assistant Backend on http://127.0.0.1:8001 ..."
$env:HF_HUB_OFFLINE = "1"
$pAssistantBackend = Start-Process -FilePath $assistantPython -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8001" -WorkingDirectory $assistantBackendDir -PassThru

Write-Host "Starting Main Application Frontend on http://127.0.0.1:3000 ..."
$pFrontend = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "3000" -WorkingDirectory $frontendDir -PassThru

@{
    main_backend_pid = $pMainBackend.Id
    assistant_backend_pid = $pAssistantBackend.Id
    frontend_pid = $pFrontend.Id
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Write-Host "All services launched. Primary URL: http://127.0.0.1:3000"
