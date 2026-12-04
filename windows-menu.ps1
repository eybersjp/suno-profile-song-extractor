$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$OutputDir = Join-Path $Root "output"

function Write-Header {
    Clear-Host
    Write-Host ""
    Write-Host "  SUNO PROFILE SONG EXTRACTOR" -ForegroundColor Cyan
    Write-Host "  Windows Menu Runner" -ForegroundColor DarkCyan
    Write-Host "  ---------------------------------------------" -ForegroundColor DarkGray
    Write-Host "  Extract public Suno catalogue data to JSON, CSV and audio."
    Write-Host ""
}
function Pause-Menu { Write-Host ""; Read-Host "Press Enter to return to the menu" | Out-Null }
function Get-Python {
    if (Test-Path $VenvPython) { return $VenvPython }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 --version 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return "py" }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        & python --version 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return "python" }
    }
    return $null
}
function Initialize-Environment {
    if (-not (Test-Path $VenvPython)) {
        $launcher = Get-Python
        if (-not $launcher) {
            Write-Host "Python 3.11 or newer was not found." -ForegroundColor Red
            Write-Host "Install Python from https://www.python.org/downloads/windows/ and enable the Python Launcher."
            return $false
        }
        Write-Host "Creating the project environment..."
        if ($launcher -eq "py") {
            & py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
            if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.11+ is required. Please upgrade Python." -ForegroundColor Red; return $false }
            & py -3 -m venv (Join-Path $Root ".venv")
        } else {
            & python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
            if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.11+ is required. Please upgrade Python." -ForegroundColor Red; return $false }
            & python -m venv (Join-Path $Root ".venv")
        }
        if ($LASTEXITCODE -ne 0) { return $false }
    }
    Write-Host "Installing/updating the extractor..."
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { return $false }
    & $VenvPython -m pip install -e $Root
    if ($LASTEXITCODE -ne 0) { return $false }
    return $true
}
function Ensure-Ready {
    if (-not (Test-Path $VenvPython)) {
        if (-not (Initialize-Environment)) { return $false }
    }
    return $true
}
function Invoke-Extract {
    param([string[]]$Options)
    if (-not (Ensure-Ready)) {
        Write-Host "Setup could not be completed." -ForegroundColor Red
        Pause-Menu
        return
    }
    Write-Host ""
    $profile = Read-Host "Enter the Suno profile URL or handle (example: @after_silence)"
    if ([string]::IsNullOrWhiteSpace($profile)) { return }
    Write-Host ""
    Write-Host "Starting extraction for $profile ..." -ForegroundColor Cyan
    Push-Location $Root
    try {
        & $VenvPython -m suno_profile_extractor profile $profile --output $OutputDir @Options
        if ($LASTEXITCODE -eq 0) {
            Write-Host ""
            Write-Host "Extraction completed." -ForegroundColor Green
            $open = Read-Host "Open the output folder now? (Y/N)"
            if ($open -match '^(Y|y)') {
                $handle = ($profile -replace '^https?://suno\.com/@?', '' -replace '^@', '').Trim('/')
                $folder = Join-Path $OutputDir $handle
                if (Test-Path $folder) { Start-Process explorer.exe $folder }
                else { Start-Process explorer.exe $OutputDir }
            }
        } else {
            Write-Host "Extraction ended with an error. Review the messages above." -ForegroundColor Yellow
        }
    } finally { Pop-Location }
    Pause-Menu
}
function Install-MediaSupport {
    if (-not (Ensure-Ready)) { return $false }
    & $VenvPython -c "import imageio_ffmpeg" 2>$null
    if ($LASTEXITCODE -eq 0) { return $true }
    Write-Host "Installing audio extraction support (imageio-ffmpeg)..."
    & $VenvPython -m pip install -e "${Root}[media]"
    return ($LASTEXITCODE -eq 0)
}
function Install-BrowserFallback {
    if (-not (Ensure-Ready)) { return $false }
    Write-Host "Installing Playwright browser support..."
    & $VenvPython -m pip install -e "$Root[browser]"
    if ($LASTEXITCODE -ne 0) { return $false }
    & $VenvPython -m playwright install chromium
    return ($LASTEXITCODE -eq 0)
}

while ($true) {
    Write-Header
    Write-Host "  1. Extract complete profile (recommended)"
    Write-Host "  2. Quick extraction (skip detailed song hydration)"
    Write-Host "  3. Extract profile and download available audio (MP3 / M4A)"
    Write-Host "  4. Extract using browser fallback"
    Write-Host "  5. Install / repair application"
    Write-Host "  6. Run diagnostics"
    Write-Host "  7. Open extracted files"
    Write-Host "  8. Open project on GitHub"
    Write-Host "  9. Exit"
    Write-Host ""
    $choice = Read-Host "Select an option (1-9)"
    switch ($choice) {
        "1" { Invoke-Extract -Options @() }
        "2" { Invoke-Extract -Options @("--no-hydrate") }
        "3" {
            if (Install-MediaSupport) { Invoke-Extract -Options @("--download-audio") }
            else { Write-Host "Audio support installation failed. Check your internet connection and try again." -ForegroundColor Red; Pause-Menu }
        }
        "4" {
            if (Install-BrowserFallback) {
                $visible = Read-Host "Show the Chromium browser while extracting? (Y/N)"
                $extractOptions = @("--browser-fallback")
                if ($visible -match '^(Y|y)') { $extractOptions += "--visible-browser" }
                Invoke-Extract -Options $extractOptions
            } else {
                Write-Host "Browser fallback setup failed." -ForegroundColor Red
                Pause-Menu
            }
        }
        "5" {
            if (Initialize-Environment) { Write-Host "Application is ready." -ForegroundColor Green }
            else { Write-Host "Installation failed." -ForegroundColor Red }
            Pause-Menu
        }
        "6" {
            if (Ensure-Ready) {
                Push-Location $Root
                & $VenvPython -m suno_profile_extractor version
                & $VenvPython -c "import sys, httpx, pydantic, typer, rich; print('Python:', sys.version.split()[0]); print('Core dependencies: OK')"
                & $VenvPython -c "import imageio_ffmpeg; print('Audio fallback: READY')" 2>$null
                if ($LASTEXITCODE -ne 0) { Write-Host "Audio fallback: NOT INSTALLED (option 3 installs it automatically)" -ForegroundColor Yellow }
                Pop-Location
            }
            Pause-Menu
        }
        "7" {
            if (-not (Test-Path $OutputDir)) { New-Item -ItemType Directory -Path $OutputDir | Out-Null }
            Start-Process explorer.exe $OutputDir
        }
        "8" { Start-Process "https://github.com/eybersjp/suno-profile-song-extractor" }
        "9" { return }
        default { Write-Host "Please choose a number from 1 to 9." -ForegroundColor Yellow; Start-Sleep -Seconds 1 }
    }
}
