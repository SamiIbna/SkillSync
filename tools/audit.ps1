$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "== SkillSync Audit ==" -ForegroundColor Cyan
Write-Host "Repo:" (Get-Location)

if (!(Test-Path ".\.venv\Scripts\python.exe")) {
  Write-Host "Creating venv..." -ForegroundColor Yellow
  py -3.12 -m venv .venv
}

Write-Host "Installing deps..." -ForegroundColor Yellow
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install pytest ruff bandit pip-audit

Write-Host "`n== Python compile ==" -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m compileall app | Out-Host

Write-Host "`n== Ruff lint ==" -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m ruff check app tests 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Ruff found issues (review output)" -ForegroundColor Yellow
}

Write-Host "`n== Bandit security scan ==" -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m bandit -r app -ll -q
if ($LASTEXITCODE -ne 0) {
  Write-Host "Bandit found issues (review output)" -ForegroundColor Yellow
}

Write-Host "`n== pip-audit (dependency vulns) ==" -ForegroundColor Cyan
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  .\.venv\Scripts\python.exe -m pip_audit
  if ($LASTEXITCODE -ne 0) {
    Write-Host "pip-audit found issues OR tool not supported in your env" -ForegroundColor Yellow
  }
} finally {
  $ErrorActionPreference = $prevEap
}

Write-Host "`n== Targeted scans ==" -ForegroundColor Cyan

function Invoke-PatternScan {
  param(
    [Parameter(Mandatory = $true)][string]$Pattern,
    [Parameter(Mandatory = $true)][string[]]$Paths
  )

  $rgCmd = Get-Command rg -ErrorAction SilentlyContinue
  if ($rgCmd) {
    & rg -n --glob "!**/.venv/**" --glob "!**/__pycache__/**" --glob "!**/.git/**" --glob "!**/migrations/**" `
      --glob "*.py" --glob "*.html" --glob "*.md" --glob "*.js" --glob "*.css" --glob "*.txt" --glob "*.ps1" `
      $Pattern @Paths | Out-Host
    return
  }

  Write-Host "rg not found; using Select-String fallback for pattern: $Pattern" -ForegroundColor Yellow
  $allowedExt = @(".py", ".html", ".md", ".js", ".css", ".txt", ".ps1")
  foreach ($p in $Paths) {
    if (!(Test-Path $p)) { continue }

    $target = Get-Item $p -ErrorAction SilentlyContinue
    if ($null -eq $target) { continue }

    $files = @()
    if ($target.PSIsContainer) {
      $files = Get-ChildItem -Path $p -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
        $_.Extension -in $allowedExt -and
        $_.FullName -notmatch '\\\.venv\\' -and
        $_.FullName -notmatch '\\__pycache__\\' -and
        $_.FullName -notmatch '\\\.git\\' -and
        $_.FullName -notmatch '\\migrations\\'
      }
    } else {
      if ($target.Extension -in $allowedExt) {
        $files = @($target)
      }
    }

    if ($files.Count -gt 0) {
      $files |
        Select-String -Pattern $Pattern -AllMatches -ErrorAction SilentlyContinue |
        ForEach-Object { "{0}:{1}: {2}" -f $_.Path, $_.LineNumber, $_.Line.Trim() } |
        Out-Host
    }
  }
}

Invoke-PatternScan -Pattern "app\.run\(.*debug\s*=\s*True" -Paths @(".")
Invoke-PatternScan -Pattern "\?k=" -Paths @("app", "README.md")
Invoke-PatternScan -Pattern "db\.create_all\(" -Paths @("app")
Invoke-PatternScan -Pattern "static.*uploads|/static/uploads|PRIVATE_UPLOAD_DIR|UPLOAD_FOLDER" -Paths @("app")

if (Test-Path ".\tests") {
  Write-Host "`n== Pytest ==" -ForegroundColor Cyan
  .\.venv\Scripts\python.exe -m pytest -q
} else {
  Write-Host "`nNo tests folder yet. Create minimal tests (RBAC/auth/cert)." -ForegroundColor Yellow
}

Write-Host "`n== Done. ==" -ForegroundColor Green
