param([switch]$NoStart)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function New-HexSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([System.BitConverter]::ToString($bytes)).Replace("-", "").ToLowerInvariant()
}
if (!(Test-Path ".env")) {
    $lines = @(
        "POSTGRES_PASSWORD=$(New-HexSecret)"
        "JWT_SECRET=$(New-HexSecret)"
        "COOKIE_SECURE=false"
        "ENVIRONMENT=development"
    )
    $lines | Set-Content -Path ".env" -Encoding ASCII
    Write-Host "Created local .env with generated secrets."
} else {
    Write-Host "Existing .env preserved."
}
if ($NoStart) { return }
docker compose version
if ($LASTEXITCODE -ne 0) { throw "Docker Compose is required. Start Docker Desktop." }
docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw "Startup failed. Run docker compose logs to inspect." }
Write-Host "TraceAI dashboard: http://localhost:3000"
Write-Host "API documentation: http://localhost:8000/docs"
