# CoE.Report.psm1 - HTML dashboard (inline SVG avatars, score bars, 2x2 chart)

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.People.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.Intake.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.Chargeback.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.Governance.psm1')

function Get-CoEAvatarSvg {
    param([Parameter(Mandatory)]$Member, [int]$Size = 72)
    $color = Get-CoEMemberColor $Member.id
    $ini = Get-CoEInitials $Member.name
    $nm = ConvertTo-CoEHtml $Member.name
    @"
<svg width="$Size" height="$Size" viewBox="0 0 72 72" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="$nm">
<defs><clipPath id="av$($Member.id)"><circle cx="36" cy="36" r="36"/></clipPath></defs>
<circle cx="36" cy="36" r="36" fill="$color"/>
<g clip-path="url(#av$($Member.id))"><circle cx="36" cy="28" r="12" fill="#fff" fill-opacity=".9"/><ellipse cx="36" cy="68" rx="24" ry="22" fill="#fff" fill-opacity=".9"/></g>
<rect x="38" y="48" width="34" height="22" rx="11" fill="#111827" fill-opacity=".85"/>
<text x="55" y="63" font-family="Segoe UI,Arial" font-size="13" font-weight="700" fill="#fff" text-anchor="middle">$ini</text>
</svg>
"@
}

function Get-CoEScoreBar {
    param([double]$Value, [double]$Max = 100, [string]$Color = '#2563eb')
    $pct = [int](ConvertTo-CoERounded ([math]::Min(100, ($Value / $Max) * 100)))
    return "<div class='bar'><div class='fill' style='width:$pct%;background:$Color'></div></div>"
}

function Get-CoEQuadrantSvg {
    param([Parameter(Mandatory)]$Projects)
    $thr = (Get-CoEConfig).quadrant_threshold
    $x0 = 50; $y0 = 40; $w = 420; $h = 270
    $qx = [int]($x0 + (($thr - 1) / 4) * $w)
    $qy = [int]($y0 + $h - (($thr - 1) / 4) * $h)
    $dots = foreach ($p in $Projects) {
        $cx = [int]($x0 + (($p.feasibility - 1) / 4) * $w)
        $cy = [int]($y0 + $h - (($p.value - 1) / 4) * $h)
        switch ($p.risk_tier) { 'High' { $col = '#dc2626' } 'Medium' { $col = '#d97706' } default { $col = '#059669' } }
        "<circle cx='$cx' cy='$cy' r='10' fill='$col' fill-opacity='.85' stroke='#fff' stroke-width='2'/><text x='$($cx + 14)' y='$($cy + 4)' font-size='11' fill='#111827' font-family='Segoe UI,Arial'>$(ConvertTo-CoEHtml $p.name)</text>"
    }
    $rw = $x0 + $w - $qx; $lw = $qx - $x0; $th = $qy - $y0; $bh = $y0 + $h - $qy
    @"
<svg viewBox="0 0 640 360" xmlns="http://www.w3.org/2000/svg" class="chart">
<rect x="$x0" y="$y0" width="$w" height="$h" fill="#f8fafc" stroke="#cbd5e1"/>
<rect x="$qx" y="$y0" width="$rw" height="$th" fill="#dcfce7"/><rect x="$x0" y="$y0" width="$lw" height="$th" fill="#fef9c3"/>
<rect x="$qx" y="$qy" width="$rw" height="$bh" fill="#dbeafe"/><rect x="$x0" y="$qy" width="$lw" height="$bh" fill="#f1f5f9"/>
<text x="$($qx + 8)" y="58" font-size="12" font-weight="700" fill="#166534" font-family="Segoe UI,Arial">QUICK WIN</text>
<text x="58" y="58" font-size="12" font-weight="700" fill="#854d0e" font-family="Segoe UI,Arial">STRATEGIC BET</text>
<text x="$($qx + 8)" y="$($qy + 18)" font-size="12" font-weight="700" fill="#1e40af" font-family="Segoe UI,Arial">FILL-IN</text>
<text x="58" y="$($qy + 18)" font-size="12" font-weight="700" fill="#475569" font-family="Segoe UI,Arial">DEPRIORITIZE</text>
$($dots -join "`n")
<text x="260" y="345" font-size="12" fill="#334155" font-family="Segoe UI,Arial">Feasibility (low to high)</text>
<text x="14" y="190" font-size="12" fill="#334155" font-family="Segoe UI,Arial" transform="rotate(-90 14 190)">Business value</text>
</svg>
"@
}

function New-CoEDashboard {
    [CmdletBinding()]
    param(
        [string]$OutDir = (Get-CoEPath 'output'),
        [switch]$Open
    )
    if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }
    $cfg = Get-CoEConfig
    $members = @(Get-CoEMember)
    $projects = @(Get-CoEScoredProject)
    $rep = Get-CoEBudgetReport
    $byName = @{}
    foreach ($m in $members) { $byName[$m.name] = $m }
    $enc = { param($t) ConvertTo-CoEHtml $t }

    $memberCards = foreach ($m in $members) {
        $score = Get-CoEMemberScore $m
        $pill = ''
        if ($m.steering) { $pill = "<span class='pill gold'>Steering</span>" }
        @"
<div class='card member'>$(Get-CoEAvatarSvg $m 72)<div style='flex:1'>
<b>$(& $enc $m.name)</b> $pill
<div class='mut'>$(& $enc $m.role) &middot; $(& $enc $m.dept)</div>
<div class='mut'>$(& $enc ($m.skills -join ', '))</div>
<div style='font-size:13px'>CoE score <b>$score</b>/100</div>$(Get-CoEScoreBar $score 100 (Get-CoEMemberColor $m.id))
<div class='mut'>Expertise $($m.expertise) &bull; Delivery $($m.delivery) &bull; Collaboration $($m.collaboration)</div>
</div></div>
"@
    }

    $roleRows = foreach ($kv in (Get-CoERoleCatalog).GetEnumerator()) { "<tr><td><b>$(& $enc $kv.Key)</b></td><td>$(& $enc $kv.Value)</td></tr>" }

    $projectCards = foreach ($p in ($projects | Sort-Object weighted -Descending)) {
        switch ($p.decision) { 'Approve' { $dc = 'green' } 'Reject' { $dc = 'red' } default { $dc = 'amber' } }
        switch ($p.risk_tier) { 'High' { $tc = 'red' } 'Medium' { $tc = 'amber' } default { $tc = 'green' } }
        $ownerSvg = ''
        if ($byName.ContainsKey($p.owner)) { $ownerSvg = Get-CoEAvatarSvg $byName[$p.owner] 36 }
        @"
<div class='card'><div style='display:flex;justify-content:space-between;gap:8px'><b>$(& $enc $p.name)</b><span class='pill $dc'>$(& $enc $p.decision)</span></div>
<div class='mut'>$(& $enc $p.problem)</div>
<div style='display:flex;align-items:center;gap:8px;font-size:13px;margin:6px 0'>$ownerSvg<span>Owner <b>$(& $enc $p.owner)</b> &middot; $(& $enc $p.team)</span></div>
<div class='scorebig'>$($p.weighted)<small>/100</small></div>$(Get-CoEScoreBar $p.weighted 100 '#2563eb')
<table><tr><td>Value</td><td class='num'>$($p.value)/5</td><td>Data</td><td class='num'>$($p.data_readiness)/5</td></tr>
<tr><td>Complexity</td><td class='num'>$($p.complexity)/5</td><td>Effort</td><td class='num'>$($p.effort)/5</td></tr>
<tr><td>Risk</td><td class='num'>$($p.risk)/5</td><td>Tier</td><td class='num'><span class='pill $tc'>$($p.risk_tier)</span></td></tr>
<tr><td>ROI Y1</td><td class='num'>$($p.roi_pct)%</td><td>Payback</td><td class='num'>$($p.payback_months) mo</td></tr></table>
<div class='mut'>$(& $enc $p.quadrant) &middot; $(& $enc $p.status) &middot; model $(& $enc $p.model)</div></div>
"@
    }

    $budgetRows = foreach ($e in ($rep.projects | Sort-Object pct -Descending)) {
        switch ($e.level) { 'BREACH' { $lc = 'red' } 'WARNING' { $lc = 'amber' } 'WATCH' { $lc = 'amber' } 'OK' { $lc = 'green' } default { $lc = 'gray' } }
        "<tr><td>$(& $enc $e.project)</td><td>$(& $enc $e.team)</td><td>$($e.model)</td><td class='num'>$(Format-CoEMoney $e.budget_cost)</td><td class='num'>$(Format-CoEMoney $e.spend)</td><td class='num'>$([int](ConvertTo-CoERounded ($e.pct * 100)))%</td><td class='num'>$(Format-CoEMoney $e.run_rate_month)</td><td><span class='pill $lc'>$($e.level)</span></td></tr>"
    }
    $teamRows = foreach ($t in $rep.teams) {
        "<tr><td>$(& $enc $t.team)</td><td class='num'>$(Format-CoEMoney $t.budget_cost)</td><td class='num'>$(Format-CoEMoney $t.spend)</td><td class='num'>$(Format-CoEMoney $t.variance)</td></tr>"
    }

    $reviewRows = foreach ($p in ($projects | Sort-Object risk -Descending)) {
        foreach ($r in ($p | Get-CoEReview)) {
            if ($r.Decision -eq 'Approved') { $rc = 'green' } else { $rc = 'amber' }
            "<tr><td>$(& $enc $r.Project)</td><td>$($r.Reviewer)</td><td><span class='pill $rc'>$($r.Decision)</span></td><td>$(& $enc $r.Condition)</td></tr>"
        }
    }
    $top = $projects | Sort-Object risk -Descending | Select-Object -First 1
    $checkRows = foreach ($c in (Get-CoERiskChecklist $top)) {
        if ($c.Status -eq 'Pass') { $cc = 'green' } else { $cc = 'red' }
        "<tr><td>$(& $enc $c.Area)</td><td>$(& $enc $c.Question)</td><td><span class='pill $cc'>$($c.Status)</span></td></tr>"
    }

    $steering = @($members | Where-Object { $_.steering }).Count
    $avg = [int](ConvertTo-CoERounded (($projects | Measure-Object -Property weighted -Average).Average))
    $benefit = ($projects | Where-Object { $_.decision -ne 'Reject' } | Measure-Object -Property benefit_year -Sum).Sum
    $cur = $cfg.currency
    $stamp = Get-Date -Format 'dd MMM yyyy, HH:mm'
    $w = $cfg.weights

    $css = @'
:root{--bg:#f1f5f9;--card:#fff;--ink:#0f172a;--mut:#64748b;--line:#e2e8f0}
@media (prefers-color-scheme:dark){:root{--bg:#0b1220;--card:#131c2e;--ink:#e5e7eb;--mut:#94a3b8;--line:#243049}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:'Segoe UI',Arial,sans-serif}
main{max-width:1200px;margin:0 auto;padding:20px}
.banner{background:linear-gradient(135deg,#1e3a8a,#7c3aed);color:#fff;padding:34px 20px 54px}
.banner h1{margin:0;font-size:34px}.banner p{margin:6px 0 0;color:#e0e7ff}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:-36px}
.stat,.card{background:var(--card);border-radius:12px;padding:14px 16px;box-shadow:0 2px 8px #0002}
.stat b{font-size:24px;display:block}.stat span,.mut{color:var(--mut);font-size:13px}
h2{margin:34px 0 12px;font-size:20px;border-left:5px solid #2563eb;padding-left:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px}
.member{display:flex;gap:12px;align-items:flex-start}
.bar{height:8px;background:var(--line);border-radius:6px;overflow:hidden;margin:4px 0}.fill{height:100%;border-radius:6px}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;font-weight:600}
.gold{background:#fef3c7;color:#92400e}.green{background:#dcfce7;color:#166534}
.amber{background:#fef9c3;color:#854d0e}.red{background:#fee2e2;color:#991b1b}.gray{background:#e2e8f0;color:#334155}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--mut);font-weight:600}.num{text-align:right}
.scorebig{font-size:32px;font-weight:800}.scorebig small{font-size:14px;color:var(--mut)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
.chart{width:100%;height:auto}footer{color:var(--mut);font-size:12px;text-align:center;padding:24px}
'@

    $html = @"
<!doctype html><html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/><title>AI CoE Dashboard</title>
<style>$css</style></head><body>
<div class="banner"><h1>$(& $enc $cfg.organization)</h1><p>Structure &middot; Intake &middot; Chargeback &middot; Governance (PowerShell edition)</p></div>
<main>
<div class="stats">
<div class="stat"><b>$($members.Count)</b><span>CoE members</span></div>
<div class="stat"><b>$steering</b><span>Steering seats</span></div>
<div class="stat"><b>$($projects.Count)</b><span>Projects</span></div>
<div class="stat"><b>$avg/100</b><span>Avg project score</span></div>
<div class="stat"><b>$cur $(Format-CoEMoney $rep.total_spend)</b><span>Token spend, last $($rep.window_days)d</span></div>
<div class="stat"><b>$cur $(Format-CoEMoney $benefit)</b><span>Annual benefit pipeline</span></div>
</div>
<h2>Team and roles</h2><div class="grid">$($memberCards -join "`n")</div>
<h2>Role responsibilities</h2><div class="card"><table><tr><th>Role</th><th>Responsibility</th></tr>$($roleRows -join "`n")</table></div>
<h2>Projects: intake score, ROI and decision</h2><div class="grid">$($projectCards -join "`n")</div>
<h2>Value vs feasibility (colour = risk tier)</h2>
<div class="two"><div class="card">$(Get-CoEQuadrantSvg $projects)</div>
<div class="card"><b>Reading the chart</b><p class="mut">Top-right are quick wins. Top-left are strategic bets needing data or engineering effort. Red dots carry high risk and need conditional legal, ethics and security sign-off.</p>
<p class="mut">Weights: value $('{0:P0}' -f $w.value), data readiness $('{0:P0}' -f $w.data_readiness), low complexity $('{0:P0}' -f $w.complexity), low risk $('{0:P0}' -f $w.risk), low effort $('{0:P0}' -f $w.effort).</p></div></div>
<h2>Token budgets and chargeback ($cur, last $($rep.window_days) days to $($rep.end))</h2>
<div class="card"><table><tr><th>Project</th><th>Team</th><th>Model</th><th class="num">Budget</th><th class="num">Spend</th><th class="num">Used</th><th class="num">Run-rate / mo</th><th>Alert</th></tr>$($budgetRows -join "`n")</table></div>
<div class="card" style="margin-top:14px"><b>Team chargeback</b><table><tr><th>Team</th><th class="num">Budget</th><th class="num">Spend</th><th class="num">Variance</th></tr>$($teamRows -join "`n")</table></div>
<h2>Cross-functional review sign-offs</h2>
<div class="card"><table><tr><th>Project</th><th>Reviewer</th><th>Decision</th><th>Condition</th></tr>$($reviewRows -join "`n")</table></div>
<div class="card" style="margin-top:14px"><b>Checklist for the highest-risk project: $(& $enc $top.name)</b> <span class="pill red">$($top.risk_tier)</span>
<p class="mut">$(Get-CoEReviewDepth $top.risk_tier)</p><table><tr><th>Area</th><th>Question</th><th>Status</th></tr>$($checkRows -join "`n")</table></div>
</main><footer>Generated by the AI CoE Platform (PowerShell) on $stamp &middot; sample data for training</footer>
</body></html>
"@
    $path = Join-Path $OutDir 'dashboard-powershell.html'
    Set-Content -Path $path -Value $html -Encoding UTF8
    Write-CoEOk "Dashboard written: $path"
    if ($Open) { Invoke-Item $path }
    return $path
}

function Export-CoEData {
    [CmdletBinding()]
    param([string]$OutDir = (Get-CoEPath 'output'))
    if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }
    Get-CoEMember | Select-Object id, name, role, dept, steering, expertise, delivery, collaboration,
        @{n = 'skills'; e = { $_.skills -join '; ' } }, @{n = 'score'; e = { Get-CoEMemberScore $_ } } |
        Export-Csv (Join-Path $OutDir 'members.csv') -NoTypeInformation -Encoding UTF8
    Get-CoEScoredProject | Export-Csv (Join-Path $OutDir 'projects-scored.csv') -NoTypeInformation -Encoding UTF8
    (Get-CoEBudgetReport).projects | Export-Csv (Join-Path $OutDir 'budget-report.csv') -NoTypeInformation -Encoding UTF8
    Write-CoEOk "CSV exports written to $OutDir"
}

Export-ModuleMember -Function New-CoEDashboard, Export-CoEData, Get-CoEAvatarSvg
