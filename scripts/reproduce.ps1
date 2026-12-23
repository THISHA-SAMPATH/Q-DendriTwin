<#
.SYNOPSIS
    Re-run Q-DendriTwin's experiments and check they still produce the
    committed numbers.

.DESCRIPTION
    Every figure quoted in README.md, docs/EXPERIMENTS.md and the ADRs comes
    from a file in experiments/results/. This script regenerates those files
    and diffs each one against the committed copy, so "reproducible" is a
    statement a reader can check in one command rather than take on trust.

    Results are regenerated in place, compared, and then restored, so a failed
    or interrupted run cannot leave the repository holding numbers that no
    longer match the documentation.

    Two environments exist on purpose (ADR-0002): qdt-serve carries the API
    stack, qdt-train carries torch, scikit-learn, RDKit and PennyLane. Each
    experiment is run under the one it needs.

.PARAMETER Full
    Also run the expensive experiments: the 32-seed quantum kernel sweep
    (~22 min), the deep leakage study (~38 min) and the feature leakage study
    (~4 min). Without this only the fast tier runs, which is about three
    minutes and still covers every claim in ADRs 0043-0048.

.PARAMETER Train
    Also retrain the segmentation model from scratch (~18 min on CPU) and
    re-export ONNX. Off by default: training writes to D:\qdt\models and would
    replace the checkpoint the application serves.

.EXAMPLE
    pwsh scripts/reproduce.ps1
    pwsh scripts/reproduce.ps1 -Full
#>

[CmdletBinding()]
param(
    [switch]$Full,
    [switch]$Train
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
# Not $serve / $train: PowerShell is case-insensitive, so $train would be
# the [switch] parameter $Train declared above, and assigning a path to a
# switch fails at binding time with a cast error that names neither.
$servePython = 'D:\qdt\envs\qdt-serve\Scripts\python.exe'
$trainPython = 'D:\qdt\envs\qdt-train\Scripts\python.exe'
$results = Join-Path $root 'experiments\results'

# name, interpreter, produced result file (empty when it writes none)
$fast = @(
    @{ Script = 'm4_keyrate.py';            Python = $servePython; Result = 'm4_keyrate.json' }
    @{ Script = 'm4_eve_detection.py';      Python = $servePython; Result = 'm4_eve_detection.json' }
    @{ Script = 'r4_dataset_overlap.py';    Python = $servePython; Result = 'r4_dataset_overlap.json' }
    @{ Script = 'r5_external_validation.py'; Python = $servePython; Result = 'r5_external_validation.json' }
    @{ Script = 'r6_failure_analysis.py';   Python = $servePython; Result = 'r6_failure_analysis.json' }
)
$slow = @(
    @{ Script = 'm4_federated.py';   Python = $trainPython; Result = 'm4_federated.json' }
    @{ Script = 'r2_leakage.py';     Python = $trainPython; Result = 'r2_leakage.json' }
    @{ Script = 'r3_deep_leakage.py'; Python = $trainPython; Result = 'r3_deep_leakage.json' }
)
$training = @(
    @{ Script = 'm3_segment.py';     Python = $trainPython; Result = 'm3_segmentation.json' }
    @{ Script = 'm3_onnx_export.py'; Python = $trainPython; Result = 'm3_onnx.json' }
)

$plan = $fast
if ($Full)  { $plan += $slow }
if ($Train) { $plan += $training }

foreach ($python in @($servePython, $trainPython)) {
    $needed = $plan | Where-Object { $_.Python -eq $python }
    if ($needed -and -not (Test-Path $python)) {
        Write-Host "Missing interpreter: $python" -ForegroundColor Red
        Write-Host 'See docs/DEVELOPMENT_SETUP.md to create the environments.'
        exit 1
    }
}

Write-Host ''
Write-Host "Q-DendriTwin reproduction - $($plan.Count) experiment(s)" -ForegroundColor Cyan
if (-not $Full)  { Write-Host '  (fast tier only; -Full adds the long studies)' -ForegroundColor DarkGray }
if (-not $Train) { Write-Host '  (not retraining; -Train rebuilds the checkpoint)' -ForegroundColor DarkGray }
Write-Host ''

$failed = @()
$backup = Join-Path ([System.IO.Path]::GetTempPath()) "qdt-reproduce-$PID"
New-Item -ItemType Directory -Force $backup | Out-Null

try {
    foreach ($step in $plan) {
        $name = $step.Script
        Write-Host "-> $name" -ForegroundColor White

        $committed = Join-Path $results $step.Result
        $saved = $null
        if (Test-Path $committed) {
            $saved = Join-Path $backup $step.Result
            Copy-Item $committed $saved -Force
        }

        & $step.Python (Join-Path $root "experiments\$name") | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "  FAILED to run (exit $LASTEXITCODE)" -ForegroundColor Red
            $failed += $name
            continue
        }

        if ($null -eq $saved) {
            Write-Host '  ran; no committed baseline to compare' -ForegroundColor DarkGray
            continue
        }

        & $servePython (Join-Path $root 'scripts\verify_results.py') $saved $committed
        if ($LASTEXITCODE -ne 0) { $failed += $name }
    }
}
finally {
    # Put the committed numbers back whatever happened above, so an aborted
    # run never leaves the repository disagreeing with its own documentation.
    Get-ChildItem $backup -File -ErrorAction SilentlyContinue | ForEach-Object {
        Copy-Item $_.FullName (Join-Path $results $_.Name) -Force
    }
    Remove-Item $backup -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host ''
if ($failed.Count -eq 0) {
    Write-Host "All $($plan.Count) experiment(s) reproduced the committed results." -ForegroundColor Green
    exit 0
}
Write-Host "$($failed.Count) of $($plan.Count) did not reproduce:" -ForegroundColor Red
$failed | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
exit 1
