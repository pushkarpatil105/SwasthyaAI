# Disposable local preview. Keep the frontend and API on the same loopback host.
param([switch]$Alternate)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
$previousPort = $env:DEMO_PORT
$previousApi = $env:VITE_API_BASE_URL
try {
    if (Test-Path -LiteralPath "$PSScriptRoot\.local-ai\ollama.exe") {
        try { & "$PSScriptRoot\start-health-chat.ps1" }
        catch { Write-Warning "Health chat offline. $($_.Exception.Message)" }
    }
    $port = if ($Alternate) { 5175 } else { 5174 }
    $env:DEMO_PORT = if ($Alternate) { '8003' } else { '8002' }
    $env:VITE_API_BASE_URL = "http://127.0.0.1:$env:DEMO_PORT/api"
    $frontend = Start-Process -FilePath 'node.exe' -WorkingDirectory "$PSScriptRoot\frontend" -ArgumentList "node_modules/vite/bin/vite.js --host 127.0.0.1 --port $port --strictPort" -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 2
    if ($frontend.HasExited) { throw "Could not start Vite. Check dependencies and port $port." }
    Write-Output "Demo at http://127.0.0.1:$port/ after the API starts. Press Ctrl+C to exit."
    & "$PSScriptRoot\backend\.venv\Scripts\python.exe" backend/demo.py
} finally {
    if ($frontend -and !$frontend.HasExited) { Stop-Process -InputObject $frontend }
    $env:VITE_API_BASE_URL = $previousApi
    $env:DEMO_PORT = $previousPort
    Pop-Location
}
