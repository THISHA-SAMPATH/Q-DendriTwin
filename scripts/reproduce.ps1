<#
.SYNOPSIS
  Check that this project's reported results still come from its code.

.DESCRIPTION
  A thin wrapper over tools/reprodiff, kept because the commands below are
  long and the interpreter paths are specific to this machine. Everything of
  substance -- the comparison, the restore, the citation check -- lives in the
  tool, which is tested on its own (101 tests) and has no dependencies.

  Both halves run:
    verify   re-runs each experiment and diffs the fresh result against the
             committed one, field by field, to a relative tolerance of 1e-9
    cite     checks that figures quoted in README.md and docs/ resolve to a
             path in a committed result file

  Committed results are saved aside before anything runs and restored
  afterwards whatever happens, so an interrupted run cannot leave the
  repository holding numbers that disagree with its own documentation.

.PARAMETER Full
  Also run the long studies: the 32-seed kernel sweep (~22 min) and the deep
  leakage experiment (~38 min).

.PARAMETER Train
  Also retrain the segmentation model (~18 min on CPU). Off by default: it
  overwrites the checkpoint the application serves.

.PARAMETER CiteOnly
  Check the cited figures and run no experiments. Takes about a second.

.EXAMPLE
  .\scripts\reproduce.ps1
.EXAMPLE
  .\scripts\reproduce.ps1 -CiteOnly
#>
[CmdletBinding()]
param(
    [switch]$Full,
    [switch]$Train,
    [switch]$CiteOnly
)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot

# Not $serve / $train: PowerShell is case-insensitive, so $train would be the
# [switch] parameter $Train declared above, and assigning a path to a switch
# fails at binding time with a cast error that names neither.
$servePython = 'D:\qdt\envs\qdt-serve\Scripts\python.exe'

if (-not (Test-Path $servePython)) {
    Write-Error "No interpreter at $servePython. See README.md for the environment layout."
}

$env:PYTHONPATH = Join-Path $repository 'tools\reprodiff'

if ($CiteOnly) {
    & $servePython -m reprodiff -m (Join-Path $repository 'reprodiff.toml') cite
    exit $LASTEXITCODE
}

$tag = 'fast'
if ($Full -or $Train) { $tag = $null }

$arguments = @('-m', 'reprodiff', '-m', (Join-Path $repository 'reprodiff.toml'), 'check')
if ($tag) { $arguments += @('--tag', $tag) }

if (-not $Full -and -not $Train) {
    Write-Host '  (fast tier; -Full adds the long studies, -Train retrains)' -ForegroundColor DarkGray
}
if ($Train) {
    Write-Host '  -Train overwrites the checkpoint the application serves.' -ForegroundColor Yellow
}

& $servePython @arguments
exit $LASTEXITCODE
