<#
.SYNOPSIS
  Restore the original sample members/projects and regenerate simulated token usage.
#>
[CmdletBinding()]
param([switch]$SkipUsage)

$root = Split-Path -Parent $PSScriptRoot
Copy-Item (Join-Path $root 'data/seed/members.json') (Join-Path $root 'data/members.json') -Force
Copy-Item (Join-Path $root 'data/seed/projects.json') (Join-Path $root 'data/projects.json') -Force
Write-Host '  [OK]   members.json and projects.json restored from data/seed' -ForegroundColor Green

if (-not $SkipUsage) {
    $py = $null
    foreach ($n in 'python', 'python3', 'py') { $c = Get-Command $n -ErrorAction SilentlyContinue; if ($c) { $py = $c.Source; break } }
    if ($py) {
        & $py (Join-Path $root 'python/cli.py') seed
        Write-Host '  [OK]   usage.csv regenerated (60 days ending today)' -ForegroundColor Green
    }
    else { Write-Host '  [!!]   Python not found; kept existing data/usage.csv' -ForegroundColor Yellow }
}
