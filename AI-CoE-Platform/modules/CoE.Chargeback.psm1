# CoE.Chargeback.psm1 - Topic 6.3: token budgets, chargeback, alerts

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.Intake.psm1')

function Get-CoEBlendedPrice {
    param([Parameter(Mandatory)][string]$Model)
    $cfg = Get-CoEConfig
    $m = $cfg.models.$Model
    $s = $cfg.input_share
    return ($s * $m.price_per_1m_input) + ((1 - $s) * $m.price_per_1m_output)
}

function Get-CoETokenBudget {
    <# monthly tokens = requests/day x tokens/request x 30; budget adds the buffer. #>
    [CmdletBinding()]
    param([Parameter(Mandatory, ValueFromPipeline)]$Project)
    begin { $cfg = Get-CoEConfig }
    process {
        $monthly = [double]$Project.requests_per_day * $Project.tokens_per_request * 30
        $budgetTokens = [double](ConvertTo-CoERounded ($monthly * (1 + $cfg.token_buffer)))
        $budgetCost = [double](ConvertTo-CoERounded (($budgetTokens / 1000000) * (Get-CoEBlendedPrice $Project.model)))
        [pscustomobject]@{
            project_id       = $Project.id
            project          = $Project.name
            team             = $Project.team
            model            = $Project.model
            tokens_per_month = $monthly
            budget_tokens    = $budgetTokens
            budget_cost      = $budgetCost
        }
    }
}

function Get-CoEUsage {
    $path = Get-CoEPath 'data/usage.csv'
    if (-not (Test-Path $path)) { return @() }
    foreach ($r in (Import-Csv -Path $path)) {
        [pscustomobject]@{
            date = $r.date; team = $r.team; project_id = $r.project_id; project = $r.project; model = $r.model
            requests = [int]$r.requests; input_tokens = [long]$r.input_tokens; output_tokens = [long]$r.output_tokens
            cost = [double]::Parse($r.cost, [System.Globalization.CultureInfo]::InvariantCulture)
        }
    }
}

function Get-CoEAlertLevel {
    param([double]$Pct, [double[]]$Thresholds)
    if ($Pct -ge $Thresholds[2]) { return 'BREACH' }
    if ($Pct -ge $Thresholds[1]) { return 'WARNING' }
    if ($Pct -ge $Thresholds[0]) { return 'WATCH' }
    return 'OK'
}

function Get-CoEBudgetReport {
    [CmdletBinding()]
    param([int]$WindowDays = 30)
    $cfg = Get-CoEConfig
    $usage = @(Get-CoEUsage)
    $inv = [System.Globalization.CultureInfo]::InvariantCulture
    if ($usage.Count -gt 0) {
        $latest = ($usage | Sort-Object -Property date -Descending | Select-Object -First 1).date
        $endDate = [datetime]::ParseExact($latest, 'yyyy-MM-dd', $inv)
    }
    else { $endDate = Get-Date }
    $start = $endDate.AddDays(-$WindowDays).ToString('yyyy-MM-dd')
    $run7 = $endDate.AddDays(-7).ToString('yyyy-MM-dd')
    $window = @($usage | Where-Object { [string]::CompareOrdinal($_.date, $start) -gt 0 })
    $last7 = @($usage | Where-Object { [string]::CompareOrdinal($_.date, $run7) -gt 0 })

    $entries = foreach ($p in (Get-CoEProject)) {
        $b = $p | Get-CoETokenBudget
        $rows = @($window | Where-Object { $_.project_id -eq $p.id })
        $spend = 0.0; $reqs = 0
        if ($rows.Count -gt 0) {
            $spend = ($rows | Measure-Object -Property cost -Sum).Sum
            $reqs = ($rows | Measure-Object -Property requests -Sum).Sum
        }
        $r7 = @($last7 | Where-Object { $_.project_id -eq $p.id })
        $run = 0.0
        if ($r7.Count -gt 0) { $run = (($r7 | Measure-Object -Property cost -Sum).Sum / 7) * 30 }
        $pct = 0.0
        if ($b.budget_cost -gt 0) { $pct = $spend / $b.budget_cost }
        if ($spend -eq 0) { $level = 'NO USAGE' } else { $level = Get-CoEAlertLevel $pct $cfg.alert_thresholds }
        [pscustomobject]@{
            project_id = $p.id; project = $p.name; team = $p.team; model = $p.model; status = $p.status
            budget_cost = $b.budget_cost; spend = [math]::Round($spend, 2); pct = $pct
            level = $level; requests = $reqs; run_rate_month = [math]::Round($run, 2)
        }
    }
    $entries = @($entries)

    $teams = foreach ($g in ($entries | Group-Object -Property team | Sort-Object Name)) {
        $bud = ($g.Group | Measure-Object -Property budget_cost -Sum).Sum
        $sp = ($g.Group | Measure-Object -Property spend -Sum).Sum
        [pscustomobject]@{ team = $g.Name; budget_cost = $bud; spend = [math]::Round($sp, 2); variance = [math]::Round($bud - $sp, 2) }
    }
    $daily = foreach ($g in ($window | Group-Object -Property date | Sort-Object Name)) {
        [pscustomobject]@{ date = $g.Name; cost = [math]::Round(($g.Group | Measure-Object -Property cost -Sum).Sum, 2) }
    }
    [pscustomobject]@{
        end = $endDate.ToString('yyyy-MM-dd'); window_days = $WindowDays
        projects = $entries; teams = @($teams); daily = @($daily)
        total_budget = ($entries | Measure-Object -Property budget_cost -Sum).Sum
        total_spend = [math]::Round(($entries | Measure-Object -Property spend -Sum).Sum, 2)
    }
}

function Show-CoEBudget {
    $cfg = Get-CoEConfig
    $rep = Get-CoEBudgetReport
    Write-Host ('  Budget = requests/day x tokens/request x 30 days, +{0:P0} buffer. Currency: {1}. Window: last {2} days to {3}' -f $cfg.token_buffer, $cfg.currency, $rep.window_days, $rep.end) -ForegroundColor DarkGray
    Write-Host ('  {0,-26}{1,-8}{2,11}{3,11}{4,6}  {5,-20} {6}' -f 'Project', 'Model', 'Budget', 'Spend', 'Used', 'Bar', 'Alert') -ForegroundColor Yellow
    foreach ($e in ($rep.projects | Sort-Object pct -Descending)) {
        switch ($e.level) { 'BREACH' { $c = 'Red' } 'WARNING' { $c = 'DarkYellow' } 'WATCH' { $c = 'Yellow' } 'OK' { $c = 'Green' } default { $c = 'DarkGray' } }
        $bar = Get-CoEBar ([math]::Min($e.pct, 1.2)) 1.2 20
        Write-Host ('  {0,-26}{1,-8}{2,11}{3,11}{4,5:N0}%  {5,-20} {6}' -f $e.project, $e.model, (Format-CoEMoney $e.budget_cost), (Format-CoEMoney $e.spend), ($e.pct * 100), $bar, $e.level) -ForegroundColor $c
    }
    Write-Host ''
    Write-Host ('  Total budget {0}  |  Total spend {1}' -f (Format-CoEMoney $rep.total_budget), (Format-CoEMoney $rep.total_spend)) -ForegroundColor Green
}

function Show-CoETeamChargeback {
    Write-Host '  TEAM CHARGEBACK (budget vs actual, variance = budget - spend)' -ForegroundColor Yellow
    (Get-CoEBudgetReport).teams |
        Select-Object team,
        @{n = 'Budget'; e = { Format-CoEMoney $_.budget_cost } },
        @{n = 'Spend'; e = { Format-CoEMoney $_.spend } },
        @{n = 'Variance'; e = { Format-CoEMoney $_.variance } } |
        Format-Table -AutoSize
}

function Show-CoEDailySpend {
    $rep = Get-CoEBudgetReport
    if (@($rep.daily).Count -eq 0) { Write-CoEWarn 'No usage data. Run: python python/cli.py seed'; return }
    $levels = 0x2581..0x2588 | ForEach-Object { [string][char]$_ }
    $max = ($rep.daily | Measure-Object -Property cost -Maximum).Maximum
    $line = foreach ($d in $rep.daily) { $levels[[math]::Min(7, [int][math]::Floor(($d.cost / $max) * 7.999))] }
    Write-Host '  Daily CoE spend, last 30 days (weekend dips are real)' -ForegroundColor Yellow
    Write-Host ('  {0}' -f ($line -join '')) -ForegroundColor Cyan
    Write-Host ('  peak {0}/day' -f (Format-CoEMoney $max)) -ForegroundColor DarkGray
}

function Show-CoEBudgetFormula {
    param([string]$ProjectId = 'P-001')
    $p = Get-CoEProject $ProjectId | Select-Object -First 1
    $cfg = Get-CoEConfig
    $b = $p | Get-CoETokenBudget
    Write-Host "  WORKED EXAMPLE: $($p.name)" -ForegroundColor Yellow
    Write-Host ('   {0} req/day x {1} tokens x 30 days = {2} tokens/month' -f (Format-CoEMoney $p.requests_per_day), (Format-CoEMoney $p.tokens_per_request), (Format-CoEMoney $b.tokens_per_month))
    Write-Host ('   + {0:P0} buffer                      = {1} tokens budgeted' -f $cfg.token_buffer, (Format-CoEMoney $b.budget_tokens))
    Write-Host ('   x blended price ({0}) {1} per 1M    = {2} {3}/month' -f $p.model, (Get-CoEBlendedPrice $p.model), (Format-CoEMoney $b.budget_cost), $cfg.currency) -ForegroundColor Green
    Write-Host '   Alerts at 50% / 80% / 100% of budget; levers: smaller model, prompt caching, shorter prompts, batch jobs.' -ForegroundColor Gray
}

Export-ModuleMember -Function Get-CoEBlendedPrice, Get-CoETokenBudget, Get-CoEUsage, Get-CoEAlertLevel,
    Get-CoEBudgetReport, Show-CoEBudget, Show-CoETeamChargeback, Show-CoEDailySpend, Show-CoEBudgetFormula
