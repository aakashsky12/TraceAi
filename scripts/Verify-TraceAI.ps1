$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "Docker Compose status failed." }
Invoke-RestMethod "http://localhost:8000/api/v1/ready" | ConvertTo-Json -Depth 5
if (Get-Command python -ErrorAction SilentlyContinue) {
    python scripts/smoke.py
    if ($LASTEXITCODE -ne 0) { throw "Smoke test failed." }
} else { Write-Host "Python not installed; skipping Python HTTP smoke test." }
