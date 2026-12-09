# CoE.Intake.psm1 - Topic 6.2: project intake, feasibility matrix, ROI

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')

function Get-CoEProject {
    [CmdletBinding()]
    param([string]$Id)
    $projects = @(Import-CoEJson 'data/projects.json')
    if ($Id) { return @($projects | Where-Object { $_.id -eq $Id }) }
    return $projects
}

function Get-CoEProjectScore {
    <# Adds weighted score, feasibility, quadrant, risk tier, ROI, payback and decision. #>
    [CmdletBinding()]
    param([Parameter(Mandatory, ValueFromPipeline)]$Project)
    begin { $cfg = Get-CoEConfig }
    process {
        $w = $cfg.weights
        $raw = $Project.value * $w.value +
               $Project.data_readiness * $w.data_readiness +
               (6 - $Project.complexity) * $w.complexity +
               (6 - $Project.risk) * $w.risk +
               (6 - $Project.effort) * $w.effort
        $weighted = [int](ConvertTo-CoERounded ($raw * 20))
        $feas = ConvertTo-CoERounded (($Project.data_readiness + (6 - $Project.complexity) + (6 - $Project.effort)) / 3) 2
        $thr = $cfg.quadrant_threshold

        if ($Project.value -ge $thr -and $feas -ge $thr) { $quadrant = 'Quick Win' }
        elseif ($Project.value -ge $thr) { $quadrant = 'Strategic Bet' }
        elseif ($feas -ge $thr) { $quadrant = 'Fill-in' }
        else { $quadrant = 'Deprioritize' }

        if ($Project.risk -ge 4) { $tier = 'High' } elseif ($Project.risk -eq 3) { $tier = 'Medium' } else { $tier = 'Low' }

        $total = $Project.build_cost + $Project.run_cost_year
        $roi = [int](ConvertTo-CoERounded ((($Project.benefit_year - $total) / $total) * 100))
        $netMonthly = ($Project.benefit_year - $Project.run_cost_year) / 12
        if ($netMonthly -gt 0) { $payback = ConvertTo-CoERounded ($Project.build_cost / $netMonthly) 1 } else { $payback = 999 }

        if ($tier -eq 'High' -and $weighted -lt $cfg.decision.approve) { $decision = 'Defer' }
        elseif ($weighted -ge $cfg.decision.approve) { if ($tier -eq 'High') { $decision = 'Approve with conditions' } else { $decision = 'Approve' } }
        elseif ($weighted -ge $cfg.decision.conditional) { $decision = 'Approve with conditions' }
        else { $decision = 'Reject' }

        $h = [ordered]@{}
        foreach ($p in $Project.PSObject.Properties) { $h[$p.Name] = $p.Value }
        $h['weighted'] = $weighted
        $h['feasibility'] = $feas
        $h['quadrant'] = $quadrant
        $h['risk_tier'] = $tier
        $h['roi_pct'] = $roi
        $h['payback_months'] = $payback
        $h['decision'] = $decision
        [pscustomobject]$h
    }
}

function Get-CoEScoredProject {
    return @(Get-CoEProject | Get-CoEProjectScore)
}

function Add-CoEProject {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string]$Owner,
        [Parameter(Mandatory)][string]$Team,
        [string]$Problem = '',
        [ValidateSet('small', 'medium', 'large')][string]$Model = 'small',
        [Parameter(Mandatory)][ValidateRange(1, 5)][int]$Value,
        [Parameter(Mandatory)][ValidateRange(1, 5)][int]$DataReadiness,
        [Parameter(Mandatory)][ValidateRange(1, 5)][int]$Complexity,
        [Parameter(Mandatory)][ValidateRange(1, 5)][int]$Risk,
        [Parameter(Mandatory)][ValidateRange(1, 5)][int]$Effort,
        [double]$BuildCost = 0, [double]$RunCostYear = 0, [double]$BenefitYear = 0,
        [int]$RequestsPerDay = 100, [int]$TokensPerRequest = 2000
    )
    $projects = @(Import-CoEJson 'data/projects.json')
    $n = 1
    if ($projects.Count -gt 0) {
        $n = (($projects | ForEach-Object { [int]($_.id -replace '^P-', '') }) | Measure-Object -Maximum).Maximum + 1
    }
    $project = [pscustomobject][ordered]@{
        id = ('P-{0:000}' -f $n); name = $Name; owner = $Owner; team = $Team; problem = $Problem
        model = $Model; status = 'Intake'
        value = $Value; data_readiness = $DataReadiness; complexity = $Complexity; risk = $Risk; effort = $Effort
        build_cost = $BuildCost; run_cost_year = $RunCostYear; benefit_year = $BenefitYear
        requests_per_day = $RequestsPerDay; tokens_per_request = $TokensPerRequest; usage_bias = 1.0
    }
    Save-CoEJson 'data/projects.json' ($projects + $project)
    $scored = $project | Get-CoEProjectScore
    Write-Host ('  + Intake {0}  {1,-26} score {2,3}/100  {3,-13} -> {4}' -f $scored.id, $scored.name, $scored.weighted, $scored.quadrant, $scored.decision) -ForegroundColor Green
    return $scored
}

function Show-CoEFeasibility {
    $cfg = Get-CoEConfig
    $w = $cfg.weights
    Write-Host ('  Weights: Value {0:P0} | Data {1:P0} | Low complexity {2:P0} | Low risk {3:P0} | Low effort {4:P0}' -f $w.value, $w.data_readiness, $w.complexity, $w.risk, $w.effort) -ForegroundColor DarkGray
    Get-CoEScoredProject | Sort-Object weighted -Descending |
        Select-Object @{n = 'Project'; e = { $_.name } }, @{n = 'Val'; e = { $_.value } }, @{n = 'Data'; e = { $_.data_readiness } },
        @{n = 'Cmplx'; e = { $_.complexity } }, @{n = 'Risk'; e = { $_.risk } }, @{n = 'Effort'; e = { $_.effort } },
        @{n = 'Score'; e = { $_.weighted } }, @{n = 'Bar'; e = { Get-CoEBar $_.weighted 100 20 } },
        @{n = 'Quadrant'; e = { $_.quadrant } }, @{n = 'Decision'; e = { $_.decision } } |
        Format-Table -AutoSize
}

function Show-CoERoi {
    Write-Host '  ROI (Year 1) = (Benefit - (Build + Run)) / (Build + Run)    Payback = Build / monthly net benefit' -ForegroundColor Yellow
    Get-CoEScoredProject | Sort-Object roi_pct -Descending |
        Select-Object @{n = 'Project'; e = { $_.name } },
        @{n = 'Build'; e = { Format-CoEMoney $_.build_cost } },
        @{n = 'Run/yr'; e = { Format-CoEMoney $_.run_cost_year } },
        @{n = 'Benefit/yr'; e = { Format-CoEMoney $_.benefit_year } },
        @{n = 'ROI %'; e = { $_.roi_pct } },
        @{n = 'Payback (mo)'; e = { $_.payback_months } } |
        Format-Table -AutoSize
}

function Show-CoEQuadrant {
    Write-Host '  VALUE vs FEASIBILITY' -ForegroundColor Yellow
    $scored = Get-CoEScoredProject
    foreach ($q in 'Quick Win', 'Strategic Bet', 'Fill-in', 'Deprioritize') {
        $names = (($scored | Where-Object { $_.quadrant -eq $q }) | ForEach-Object { $_.name }) -join ', '
        if (-not $names) { $names = '-' }
        switch ($q) { 'Quick Win' { $c = 'Green' } 'Strategic Bet' { $c = 'Yellow' } 'Fill-in' { $c = 'Cyan' } default { $c = 'DarkGray' } }
        Write-Host ('   {0,-14} : {1}' -f $q, $names) -ForegroundColor $c
    }
}

Export-ModuleMember -Function Get-CoEProject, Get-CoEProjectScore, Get-CoEScoredProject, Add-CoEProject,
    Show-CoEFeasibility, Show-CoERoi, Show-CoEQuadrant
