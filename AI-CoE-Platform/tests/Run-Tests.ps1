<#
.SYNOPSIS
  Dependency-free test runner (no Pester needed) for the PowerShell modules.
  Also checks parity with the Python scoring engine when Python is installed.
  Uses a temporary copy of the data, so your real data is never touched.
#>
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot

# isolate data in a temp COE_ROOT
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("coe-tests-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
foreach ($d in 'config', 'data') { Copy-Item (Join-Path $repo $d) (Join-Path $tmp $d) -Recurse }
$env:COE_ROOT = $tmp

foreach ($m in 'CoE.Common', 'CoE.People', 'CoE.Intake', 'CoE.Chargeback', 'CoE.Governance', 'CoE.Report') {
    Import-Module (Join-Path $repo "modules/$m.psm1") -Force
}

$script:pass = 0; $script:fail = 0
function Test-Case {
    param([string]$Name, [scriptblock]$Body)
    try { & $Body; $script:pass++; Write-Host "  PASS  $Name" -ForegroundColor Green }
    catch { $script:fail++; Write-Host "  FAIL  $Name  -> $($_.Exception.Message)" -ForegroundColor Red }
}
function Assert-Equal {
    param($Actual, $Expected, [string]$Label = '')
    if ("$Actual" -ne "$Expected") { throw "expected '$Expected' but got '$Actual' $Label" }
}
function Assert-True {
    param([bool]$Condition, [string]$Label = 'condition')
    if (-not $Condition) { throw "assertion failed: $Label" }
}

Write-Host "`n  AI CoE PowerShell tests" -ForegroundColor Cyan

Test-Case 'rounding is half-up' {
    Assert-Equal (ConvertTo-CoERounded 2.5) 3
    Assert-Equal (ConvertTo-CoERounded 166.666) 167
}
Test-Case 'loads 12 members and 8 projects' {
    Assert-Equal @(Get-CoEMember).Count 12
    Assert-Equal @(Get-CoEProject).Count 8
}
Test-Case 'triage project is a quick win scoring 86' {
    $p = Get-CoEProject 'P-001' | Get-CoEProjectScore
    Assert-Equal $p.weighted 86
    Assert-Equal $p.quadrant 'Quick Win'
    Assert-Equal $p.decision 'Approve'
    Assert-Equal $p.roi_pct 167
    Assert-Equal $p.payback_months 3.4
}
Test-Case 'contract copilot is high risk and deferred' {
    $p = Get-CoEProject 'P-004' | Get-CoEProjectScore
    Assert-Equal $p.risk_tier 'High'
    Assert-Equal $p.decision 'Defer'
}
Test-Case 'token budget formula (small model)' {
    $b = Get-CoEProject 'P-001' | Get-CoETokenBudget
    Assert-Equal $b.tokens_per_month 90000000
    Assert-Equal $b.budget_tokens 112500000
    Assert-Equal $b.budget_cost 8550
}
Test-Case 'alert level boundaries' {
    $t = 0.5, 0.8, 1.0
    Assert-Equal (Get-CoEAlertLevel 0.49 $t) 'OK'
    Assert-Equal (Get-CoEAlertLevel 0.50 $t) 'WATCH'
    Assert-Equal (Get-CoEAlertLevel 0.80 $t) 'WARNING'
    Assert-Equal (Get-CoEAlertLevel 1.00 $t) 'BREACH'
}
Test-Case 'add member persists, rejects duplicate, removes' {
    $null = Add-CoEMember -Name 'Test Person' -Role 'QA Lead' -Skills 'Evals' 6>$null
    Assert-Equal @(Get-CoEMember).Count 13
    $threw = $false
    try { $null = Add-CoEMember -Name 'Test Person' -Role 'QA Lead' 6>$null } catch { $threw = $true }
    Assert-True $threw 'duplicate should throw'
    Remove-CoEMember -Name 'Test Person' 6>$null
    Assert-Equal @(Get-CoEMember).Count 12
}
Test-Case 'submit project through intake' {
    $s = Add-CoEProject -Name 'Test Project' -Owner 'Neha Iyer' -Team 'IT' -Value 4 -DataReadiness 4 -Complexity 2 -Risk 2 -Effort 2 -BuildCost 1 -RunCostYear 1 -BenefitYear 10 6>$null
    Assert-Equal $s.id 'P-009'
    Assert-Equal $s.decision 'Approve'
}
Test-Case 'high risk project needs conditional sign-off' {
    $p = Get-CoEProject 'P-004' | Get-CoEProjectScore
    Assert-Equal (Get-CoESignOffStatus @($p | Get-CoEReview)) 'Conditional'
    $low = Get-CoEProject 'P-001' | Get-CoEProjectScore
    Assert-Equal (Get-CoESignOffStatus @($low | Get-CoEReview)) 'Approved'
}
Test-Case 'dashboard HTML is generated with avatars' {
    $out = Join-Path $tmp 'out'
    $path = New-CoEDashboard -OutDir $out 6>$null
    Assert-True (Test-Path $path) 'file exists'
    $html = Get-Content $path -Raw
    Assert-True ($html -match '<svg') 'has svg'
    Assert-True ($html -match 'Token budgets and chargeback') 'has budget section'
}

# ---- parity with Python ----
$py = Get-CoEPython
if ($py) {
    Test-Case 'PowerShell scoring matches Python scoring' {
        $env:COE_ROOT = $repo
        $json = (& $py (Join-Path $repo 'python/cli.py') score --json) -join "`n"
        $pyProjects = ConvertFrom-Json -InputObject $json
        $env:COE_ROOT = $tmp
        foreach ($pp in $pyProjects) {
            $ps = Get-CoEProject $pp.id | Get-CoEProjectScore
            if (-not $ps) { continue }
            Assert-Equal $ps.weighted $pp.weighted "weighted for $($pp.id)"
            Assert-Equal $ps.decision $pp.decision "decision for $($pp.id)"
            Assert-Equal $ps.roi_pct $pp.roi_pct "roi for $($pp.id)"
            Assert-Equal $ps.quadrant $pp.quadrant "quadrant for $($pp.id)"
        }
    }
}
else { Write-Host '  SKIP  Python parity (python not found)' -ForegroundColor Yellow }

Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item Env:\COE_ROOT -ErrorAction SilentlyContinue
Write-Host ("`n  {0} passed, {1} failed`n" -f $script:pass, $script:fail) -ForegroundColor $(if ($script:fail) { 'Red' } else { 'Green' })
if ($script:fail) { exit 1 }
