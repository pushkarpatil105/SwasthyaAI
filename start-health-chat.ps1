# Start the local model used by the patient chat. This never contacts Supabase.
param([switch]$Pull)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot '.local-ai\ollama.exe'
if (!(Test-Path -LiteralPath $exe)) {
    $exe = (Get-Command ollama.exe -ErrorAction Stop).Source
}
$oldHost = $env:OLLAMA_HOST
$oldCloud = $env:OLLAMA_NO_CLOUD
try {
    $port = if ($env:OLLAMA_PORT) { [int]$env:OLLAMA_PORT } else { 11434 }
    $model = if ($env:OLLAMA_MODEL) { $env:OLLAMA_MODEL } else { 'llama3.2' }
    $env:OLLAMA_HOST = "127.0.0.1:$port"
    $env:OLLAMA_NO_CLOUD = '1'
    $url = "http://$env:OLLAMA_HOST/api/tags"
    try {
        $null = Invoke-RestMethod -Uri $url -TimeoutSec 3
    } catch {
        $server = Start-Process -FilePath $exe -ArgumentList 'serve' -WindowStyle Hidden -PassThru
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            if ($server.HasExited) { throw "Ollama stopped during startup." }
            try {
                $null = Invoke-RestMethod -Uri $url -TimeoutSec 3
                break
            } catch {
                if ($i -eq 29) { throw "Ollama did not start on port $port." }
            }
        }
    }
    if ($Pull) {
        & $exe pull $model
        if ($LASTEXITCODE) { throw "Could not download $model." }
    }
    $names = (Invoke-RestMethod -Uri $url -TimeoutSec 10).models.name
    if ($names -notcontains $model -and $names -notcontains "$($model):latest") {
        throw "Missing $model. Run .\start-health-chat.ps1 -Pull to download it."
    }
    Write-Output "Health chat ready on $env:OLLAMA_HOST using $model."
} finally {
    $env:OLLAMA_HOST = $oldHost
    $env:OLLAMA_NO_CLOUD = $oldCloud
}
