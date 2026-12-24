# Use a separate local database. Keep the original ZIP and practice catalog intact.
param([string]$Catalog, [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
$old = @{}
foreach ($key in 'TWIGGY_CATALOG','DATABASE_URL','PUBLIC_URL') {
    $old[$key] = [Environment]::GetEnvironmentVariable($key)
}
try {
    if (-not $Catalog) {
        $files = @(Get-ChildItem -File -Filter '*twiggy_genie_v1.zip')
        if ($files.Count -ne 1) { throw 'Specify the organizer ZIP with -Catalog.' }
        $Catalog = $files[0].FullName
    }
    $env:TWIGGY_CATALOG = (Resolve-Path -LiteralPath $Catalog).Path
    $env:DATABASE_URL = 'sqlite:///twiggy-organizer.db'
    $env:PUBLIC_URL = "http://127.0.0.1:$Port"
    $python = '.venv\Scripts\python.exe'
    & $python -m app.seed --verify
    if ($LASTEXITCODE -ne 0) { throw 'Catalog verification failed.' }
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
} finally {
    foreach ($key in $old.Keys) { [Environment]::SetEnvironmentVariable($key, $old[$key], 'Process') }
    Pop-Location
}
