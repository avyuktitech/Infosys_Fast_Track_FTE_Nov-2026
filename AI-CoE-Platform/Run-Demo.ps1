<#
.SYNOPSIS
  AI Center of Excellence platform - interactive demo launcher (VS Code / PowerShell 5.1 or 7+).

.EXAMPLE
  .\Run-Demo.ps1                 # interactive menu
  .\Run-Demo.ps1 -All            # run every section in order (classroom flow)
  .\Run-Demo.ps1 -All -Pause     # press Enter between sections
  .\Run-Demo.ps1 -All -NoBrowser # do not open the dashboard
  .\Run-Demo.ps1 -Section 3      # run a single section (1-7)
#>
[CmdletBinding()]
param(
    [switch]$All,
    [ValidateRange(1, 7)][int]$Section,
    [switch]$Pause,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
foreach ($m in 'CoE.Common', 'CoE.People', 'CoE.Intake', 'CoE.Chargeback', 'CoE.Governance', 'CoE.Report', 'CoE.Api') {
    Import-Module (Join-Path $root "modules/$m.psm1") -Force
}
Set-CoEPause ([bool]$Pause)
$cfg = Get-CoEConfig

function Show-Banner {
    Clear-Host
    Write-Host ''
    Write-Host '    ###   ###      ####  ___   _____' -ForegroundColor Magenta
    Write-Host '   #   #   #      #     #   #  #' -ForegroundColor Magenta
    Write-Host '   #####   #      #     #   #  ####' -ForegroundColor Magenta
    Write-Host '   #   #   #      #     #   #  #' -ForegroundColor Magenta
    Write-Host '   #   #  ###      ####  ###   _____' -ForegroundColor Magenta
    Write-Host ("   {0}" -f $cfg.organization) -ForegroundColor White
    Write-Host ("   {0}" -f (Get-Date -Format 'dddd, dd MMM yyyy HH:mm')) -ForegroundColor DarkGray
}

# ---------- sections ----------
function Invoke-Section1 {
    Write-CoESection 'TOPIC 6.1  CoE STRUCTURE, ROLES AND STEERING COMMITTEE'
    Write-Host '  Executive Sponsor -> Steering Committee -> CoE Lead -> Pods -> Business Champions' -ForegroundColor Gray
    Write-Host ''
    Show-CoETeam
    Show-CoESteering
    Wait-CoEStep
    Write-Host ''
    Show-CoERoles
    Wait-CoEStep
    Write-Host ''
    Show-CoERaci
    Wait-CoEStep
}

function Invoke-Section2 {
    Write-CoESection 'ADD PEOPLE LIVE (writes to data/members.json)'
    $demoNames = 'Ravi Teja', 'Lakshmi Narayan'
    if (-not (Get-CoEMember -Name $demoNames[0])) {
        $null = Add-CoEMember -Name 'Ravi Teja' -Role 'ML Engineer' -Dept 'Engineering' -Skills 'Fine-tuning', 'Evals' -Expertise 4 -Delivery 5 -Collaboration 4
        $null = Add-CoEMember -Name 'Lakshmi Narayan' -Role 'Ethics and Risk Officer' -Dept 'Risk' -Skills 'Audit', 'Fairness' -Steering -Expertise 5 -Delivery 4 -Collaboration 5
    }
    else { Write-CoEInfo 'Demo people already added earlier (run scripts/Reset-CoEData.ps1 to start clean).' }
    Write-Host ''
    Write-Host '  Add your own person (blank name to skip):' -ForegroundColor Yellow
    $n = Read-Host '  Name'
    if ($n) {
        $r = Read-Host '  Role'
        if ($r) {
            $s = Read-Host '  Steering committee? (y/N)'
            $steer = ($s -match '^(y|yes)$')
            $null = Add-CoEMember -Name $n -Role $r -Dept 'Custom' -Skills 'New joiner' -Steering:$steer
        }
    }
    Write-Host ''
    Show-CoETeam
    Wait-CoEStep
}

function Invoke-Section3 {
    Write-CoESection 'TOPIC 6.2  PROJECT INTAKE, FEASIBILITY MATRIX AND ROI'
    Show-CoEFeasibility
    Wait-CoEStep
    Show-CoERoi
    Wait-CoEStep
    Show-CoEQuadrant
    Wait-CoEStep
    if (-not (Get-CoEScoredProject | Where-Object { $_.name -eq 'Knowledge Search Portal' })) {
        Write-Host ''
        Write-Host '  Submitting a NEW project through intake...' -ForegroundColor Yellow
        $null = Add-CoEProject -Name 'Knowledge Search Portal' -Owner 'Neha Iyer' -Team 'IT' -Problem 'Enterprise semantic search' -Model small `
            -Value 4 -DataReadiness 4 -Complexity 2 -Risk 2 -Effort 2 -BuildCost 500000 -RunCostYear 200000 -BenefitYear 1500000 -RequestsPerDay 500 -TokensPerRequest 2000
    }
    Wait-CoEStep
}

function Invoke-Section4 {
    Write-CoESection 'TOPIC 6.3  CHARGEBACKS AND TOKEN BUDGETS'
    Show-CoEBudgetFormula -ProjectId 'P-001'
    Wait-CoEStep
    Write-Host ''
    if (@(Get-CoEUsage).Count -eq 0) {
        $py = Get-CoEPython
        if ($py) { Write-CoEInfo 'No usage.csv yet, generating with Python...'; & $py (Join-Path $root 'python/cli.py') seed | Out-Null }
        else { Write-CoEWarn 'No data/usage.csv and Python is missing; budget table will be empty.' }
    }
    Show-CoEBudget
    Wait-CoEStep
    Write-Host ''
    Show-CoETeamChargeback
    Show-CoEDailySpend
    Wait-CoEStep
}

function Invoke-Section5 {
    Write-CoESection 'TOPIC 6.4  CROSS-FUNCTIONAL RISK, LEGAL AND ETHICS REVIEWS'
    Show-CoEReviewBoard
    Wait-CoEStep
    Write-Host ''
    Show-CoESignOff
    Wait-CoEStep
}

function Invoke-Section6 {
    Write-CoESection 'DASHBOARD (HTML with avatars, score bars, 2x2 chart)'
    $path = New-CoEDashboard -OutDir (Get-CoEPath 'output') -Open:(-not $NoBrowser)
    Export-CoEData
    Wait-CoEStep
}

function Invoke-Section7 {
    Write-CoESection 'PYTHON BRIDGE: REST API + LIVE DASHBOARD'
    if (-not (Get-CoEPython)) { Write-CoEWarn 'Python not found. Install Python 3.9+ and re-run this section.'; return }
    if (Start-CoEApi) {
        try {
            Show-CoEApiDemo
            if (-not (Get-CoEMember -Name 'Api Demo User')) { $null = Add-CoEMemberViaApi -Name 'Api Demo User' -Role 'Business Champion' -Dept 'Operations' -Skills 'Adoption' }
            Write-Host ''
            Write-CoEInfo 'Live dashboard: http://127.0.0.1:8080/'
            if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:8080/' }
            if ($Pause -or -not $All) { [void](Read-Host '  Press Enter to stop the API') }
        }
        finally { Stop-CoEApi }
    }
}

function Invoke-AllSections { 1..7 | ForEach-Object { & "Invoke-Section$_" } }

# ---------- entry ----------
if ($Section) { Invoke-Expression "Invoke-Section$Section"; return }
if ($All) {
    Show-Banner
    Wait-CoEStep
    # In -All mode skip the interactive prompt in section 2 by feeding blank input
    1..7 | ForEach-Object {
        if ($_ -eq 2) {
            Write-CoESection 'ADD PEOPLE LIVE (writes to data/members.json)'
            if (-not (Get-CoEMember -Name 'Ravi Teja')) {
                $null = Add-CoEMember -Name 'Ravi Teja' -Role 'ML Engineer' -Dept 'Engineering' -Skills 'Fine-tuning', 'Evals' -Expertise 4 -Delivery 5 -Collaboration 4
                $null = Add-CoEMember -Name 'Lakshmi Narayan' -Role 'Ethics and Risk Officer' -Dept 'Risk' -Skills 'Audit', 'Fairness' -Steering -Expertise 5 -Delivery 4 -Collaboration 5
            }
            else { Write-CoEInfo 'Demo people already present.' }
            Show-CoETeam
            Wait-CoEStep
        }
        else { & "Invoke-Section$_" }
    }
    Write-CoESection 'RECAP: Structure -> Intake -> Funding -> Governance'
    $rep = Get-CoEBudgetReport
    Write-Host ('  Members: {0} | Projects: {1} | Token spend (30d): {2} {3}' -f @(Get-CoEMember).Count, @(Get-CoEProject).Count, $cfg.currency, (Format-CoEMoney $rep.total_spend)) -ForegroundColor White
    Write-Host '  Demo complete. Run scripts/Reset-CoEData.ps1 to restore the original sample data.' -ForegroundColor Green
    return
}

# interactive menu
while ($true) {
    Show-Banner
    Write-Host ''
    Write-Host '   1  Team, roles, steering committee, RACI        (Topic 6.1)'
    Write-Host '   2  Add people live                               (Topic 6.1)'
    Write-Host '   3  Intake, feasibility matrix, ROI               (Topic 6.2)'
    Write-Host '   4  Token budgets, chargeback, alerts             (Topic 6.3)'
    Write-Host '   5  Risk, legal and ethics reviews                (Topic 6.4)'
    Write-Host '   6  Build HTML dashboard + CSV exports'
    Write-Host '   7  Python REST API bridge + live dashboard'
    Write-Host '   A  Run everything       R  Reset sample data       Q  Quit'
    Write-Host ''
    $choice = (Read-Host '  Choose').Trim().ToUpper()
    switch ($choice) {
        { $_ -in '1', '2', '3', '4', '5', '6', '7' } { & "Invoke-Section$choice"; [void](Read-Host "`n  [Enter] to return to menu") }
        'A' { Invoke-AllSections; [void](Read-Host "`n  [Enter] to return to menu") }
        'R' { & (Join-Path $root 'scripts/Reset-CoEData.ps1'); Start-Sleep -Seconds 1 }
        'Q' { return }
        default { Write-CoEWarn 'Unknown choice'; Start-Sleep -Milliseconds 700 }
    }
}
