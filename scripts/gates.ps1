# Runs exactly what .github/workflows/ci.yml runs, locally, before you push.
#
# Why this exists: CI went red on `0d1869b` and stayed red, because
# `ruff format --check` is a CI step that nothing local ever ran. `ruff check`
# passes on a file that `ruff format --check` rejects -- they are different
# tools answering different questions -- so a clean local lint said nothing
# about the gate that actually failed.
#
#   powershell -ExecutionPolicy Bypass -File scripts\gates.ps1
#
# Exits 0 only if every gate passes. Anything non-zero means CI would be red.

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$serve = 'D:\qdt\envs\qdt-serve\Scripts\python.exe'
$failures = @()

function Invoke-Gate {
    param([string] $Name, [scriptblock] $Body)
    Write-Host ''
    Write-Host "--- $Name" -ForegroundColor Cyan
    & $Body
    if ($LASTEXITCODE -ne 0) {
        $script:failures += $Name
        Write-Host "FAIL  $Name (exit $LASTEXITCODE)" -ForegroundColor Red
    }
    else {
        Write-Host "ok    $Name" -ForegroundColor Green
    }
}

if (-not (Test-Path $serve)) {
    Write-Host "The serving environment is missing: $serve" -ForegroundColor Red
    Write-Host 'See docs/DEVELOPMENT_SETUP.md. Without it no backend gate can run.'
    exit 2
}

# --- backend, as ci.yml runs it from the backend/ directory ------------------
Push-Location (Join-Path $root 'backend')
Invoke-Gate 'backend: ruff check'        { & $serve -m ruff check . }
Invoke-Gate 'backend: ruff format'       { & $serve -m ruff format --check . }
Invoke-Gate 'backend: pytest'            { & $serve -m pytest tests/ -q }
Pop-Location

# --- frontend, as ci.yml runs it from the frontend/ directory ----------------
Push-Location (Join-Path $root 'frontend')
Invoke-Gate 'frontend: tsc'              { npx tsc -b }
Invoke-Gate 'frontend: oxlint'           { npx oxlint src/ e2e/ }
Invoke-Gate 'frontend: unit tests'       { npm test -- --run }
Invoke-Gate 'frontend: build'            { npm run build }
Pop-Location

Write-Host ''
if ($failures.Count -gt 0) {
    Write-Host "$($failures.Count) gate(s) failed:" -ForegroundColor Red
    $failures | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host ''
    Write-Host 'Formatting failures are fixed with:  python -m ruff format .'
    exit 1
}

Write-Host 'Every CI gate passed.' -ForegroundColor Green
Write-Host ''
Write-Host 'What this did NOT check, so you are not misled:' -ForegroundColor Yellow
Write-Host '  - The Playwright end-to-end suite. Six of its twelve specs upload a real'
Write-Host '    BUSI frame and assert on what the trained models return, so it is a local'
Write-Host '    gate run with the data present, not part of CI (ADR-0077). Run it with:'
Write-Host '      cd frontend; npx playwright test'
Write-Host '  - The dendritic tests that need torch. They live in qdt-train:'
Write-Host '      D:\qdt\envs\qdt-train\Scripts\python.exe -m pytest backend/tests/ -q'
Write-Host '  - Anything needing BUSI, BUS-BRA or the checkpoints. Those tests skip.'
exit 0
