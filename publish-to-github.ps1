$ErrorActionPreference = "Stop"

$Repo = "eybersjp/suno-profile-song-extractor"
$Description = "Extract every publicly accessible song from a Suno profile to JSON, JSONL and CSV, with optional metadata hydration and MP3 download."

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "GitHub CLI is not installed." -ForegroundColor Yellow
    Write-Host "Install it with: winget install --id GitHub.cli -e"
    exit 1
}

$auth = gh auth status 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Authenticate GitHub CLI first with: gh auth login" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path ".git")) {
    git init
    git branch -M main
}

git add .
if (-not (git diff --cached --quiet)) {
    git commit -m "Initial release: Suno profile song extractor"
}

$exists = gh repo view $Repo 2>$null
if ($LASTEXITCODE -ne 0) {
    gh repo create $Repo --public --source . --remote origin --description $Description
} elseif (-not (git remote get-url origin 2>$null)) {
    git remote add origin "https://github.com/$Repo.git"
}

git push -u origin main
Write-Host "Published: https://github.com/$Repo" -ForegroundColor Green
