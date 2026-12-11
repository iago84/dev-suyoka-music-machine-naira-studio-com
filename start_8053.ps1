<#
    Lanzador local de suyoka-music-machine.naira-studio.com.

    Autolocalizable via $PSScriptRoot: no depende de donde este el repo.

    Uso:
        .\start_8053.ps1                  # arrancar en 127.0.0.1:8053
        .\start_8053.ps1 -Migrate        # migrar antes de arrancar
        .\start_8053.ps1 -Check          # manage.py check --deploy y salir si falla
        .\start_8053.ps1 -Sqlite         # forzar SQLite aunque PostgreSQL responda
        .\start_8053.ps1 -Port 8099      # otro puerto en esta ejecucion
#>
[CmdletBinding()]
param(
    [string]$Address = '127.0.0.1',
    [int]$Port = 8053,
    [switch]$Migrate,
    [switch]$Check,
    [switch]$Sqlite
)

$ErrorActionPreference = 'Stop'
$raiz = $PSScriptRoot
Set-Location $raiz

# --- Python ----------------------------------------------------------------
$venvPython = Join-Path $raiz '.venv\Scripts\python.exe'
$python = 'python'
if (Test-Path $venvPython) {
    $venvVivo = $false
    try {
        & $venvPython -c "import sys" 2>$null
        $venvVivo = ($LASTEXITCODE -eq 0)
    } catch {
        $venvVivo = $false
    }
    if ($venvVivo) {
        $python = $venvPython
        Write-Host "  Python del .venv del proyecto" -ForegroundColor DarkGray
    } else {
        Write-Host "  .venv roto: se usa el Python del sistema" -ForegroundColor Yellow
    }
} else {
    Write-Host "  sin .venv: se usa el Python del sistema" -ForegroundColor Yellow
}

# --- .env del proyecto -----------------------------------------------------
$envFile = Join-Path $raiz '.env'
$delFichero = @()
if (Test-Path $envFile) {
    foreach ($linea in Get-Content -LiteralPath $envFile) {
        $texto = $linea.Trim()
        if (-not $texto -or $texto.StartsWith('#')) { continue }
        if ($texto.StartsWith('export ')) { $texto = $texto.Substring(7).Trim() }
        $i = $texto.IndexOf('=')
        if ($i -lt 1) { continue }
        $nombre = $texto.Substring(0, $i).Trim()
        $valor = $texto.Substring($i + 1).Trim()
        if ($valor.Length -ge 2 -and $valor[0] -eq $valor[-1] -and ($valor[0] -eq '"' -or $valor[0] -eq "'")) {
            $valor = $valor.Substring(1, $valor.Length - 2)
        }
        if (-not (Test-Path "Env:$nombre")) {
            Set-Item -Path "Env:$nombre" -Value $valor
            $delFichero += $nombre
        }
    }
}
if ($delFichero.Count -gt 0) {
    Write-Host "  .env cargada: $($delFichero -join ', ')" -ForegroundColor DarkGray
}

# --- Clave de desarrollo ---------------------------------------------------
if (-not (Test-Path Env:SECRET_KEY) -and -not (Test-Path Env:DJANGO_SECRET_KEY)) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 48
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $clave = [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_').TrimEnd([char]'=')
    $env:SECRET_KEY = $clave
    $env:DJANGO_SECRET_KEY = $clave
    Write-Host "  SECRET_KEY generada para esta sesion (no se escribe en ningun sitio)" -ForegroundColor DarkGray
}

# --- Entorno local ---------------------------------------------------------
$env:DEBUG = 'True'
$env:DJANGO_DEBUG = 'True'
$env:DJANGO_ENV = 'development'
$env:SECURE_SSL_REDIRECT = 'False'
$env:DJANGO_SECURE_SSL_REDIRECT = '0'
$env:SESSION_COOKIE_SECURE = 'False'
$env:CSRF_COOKIE_SECURE = 'False'
$env:SECURE_HSTS_SECONDS = '0'
$env:DJANGO_SECURE_HSTS_SECONDS = '0'

foreach ($clave in @('DJANGO_ALLOWED_HOSTS', 'ALLOWED_HOSTS')) {
    $valores = @()
    $actual = [Environment]::GetEnvironmentVariable($clave)
    if ($actual) {
        $valores = $actual -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    }
    foreach ($local in @('127.0.0.1', 'localhost')) {
        if ($valores -notcontains $local) { $valores += $local }
    }
    Set-Item -Path "Env:$clave" -Value ($valores -join ',')
}

# --- Base de datos local ---------------------------------------------------
if (($env:DJANGO_DB -eq 'postgres') -or ($env:DATABASE_URL -match '^\s*postgres')) {
    $caerASqlite = [bool]$Sqlite
    if ($caerASqlite) {
        Write-Host "  -Sqlite: se fuerza SQLite en esta ejecucion" -ForegroundColor Yellow
    } else {
        $pgHost = if ($env:POSTGRES_HOST) { $env:POSTGRES_HOST } else { 'localhost' }
        $pgPort = if ($env:POSTGRES_PORT) { [int]$env:POSTGRES_PORT } else { 5432 }
        $pgVivo = $false
        $cliente = New-Object System.Net.Sockets.TcpClient
        try {
            $async = $cliente.BeginConnect($pgHost, $pgPort, $null, $null)
            $pgVivo = $async.AsyncWaitHandle.WaitOne(1500, $false)
            if ($pgVivo) { $cliente.EndConnect($async) }
        } catch {
            $pgVivo = $false
        } finally {
            $cliente.Close()
        }
        $caerASqlite = -not $pgVivo
        if ($caerASqlite) {
            Write-Host "  PostgreSQL ${pgHost}:${pgPort} no responde: se usa SQLite (db.sqlite3)" -ForegroundColor Yellow
        }
    }
    if ($caerASqlite) {
        $env:DJANGO_DB = 'sqlite'
        $env:DATABASE_URL = 'sqlite:///db.sqlite3'
    }
}

Write-Host "=== suyoka-music-machine.naira-studio.com en http://${Address}:$Port ===" -ForegroundColor Cyan

if ($Migrate) { & $python manage.py migrate --noinput }
if ($Check) {
    & $python manage.py check --deploy
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $python manage.py runserver "${Address}:$Port"





