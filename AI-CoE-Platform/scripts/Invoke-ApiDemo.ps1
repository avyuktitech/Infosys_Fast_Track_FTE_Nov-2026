<#
.SYNOPSIS
  Start the Python API, call it from PowerShell, add a person and submit a project, then stop it.
#>
$root = Split-Path -Parent $PSScriptRoot
foreach ($m in 'CoE.Common', 'CoE.Api') { Import-Module (Join-Path $root "modules/$m.psm1") -Force }

if (Start-CoEApi) {
    try {
        Show-CoEApiDemo
        Write-Host '  POST /api/projects' -ForegroundColor Yellow
        $new = Invoke-CoEApi -Path '/api/projects' -Method POST -Body @{
            name = 'Policy Q&A Bot'; owner = 'Neha Iyer'; team = 'Compliance'; problem = 'Answer compliance questions'
            value = 4; data_readiness = 4; complexity = 2; risk = 3; effort = 2
            build_cost = 400000; run_cost_year = 150000; benefit_year = 1100000
            requests_per_day = 300; tokens_per_request = 3000 }
        $new | Select-Object id, name, weighted, quadrant, decision, budget_cost | Format-List
    }
    finally { Stop-CoEApi }
}
