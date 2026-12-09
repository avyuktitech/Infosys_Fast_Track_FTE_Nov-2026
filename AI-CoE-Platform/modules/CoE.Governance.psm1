# CoE.Governance.psm1 - Topic 6.4: cross-functional risk, legal and ethics reviews

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')
Import-Module (Join-Path $PSScriptRoot 'CoE.Intake.psm1')

function Get-CoEReviewDepth {
    param([Parameter(Mandatory)][string]$Tier)
    switch ($Tier) {
        'Low'    { 'Fast-track (async sign-off)' }
        'Medium' { 'Standard review (one meeting)' }
        default  { 'Full committee review (all four functions)' }
    }
}

function Get-CoERiskChecklist {
    param($Project)
    # Commas between the inner arrays keep them from being flattened into one list.
    $items = @(
        @('Data privacy and PII', 'Is personal data minimised, masked and lawfully processed (DPDP Act)?', 3),
        @('IP and copyright', 'Are training, prompt and output rights covered by contract?', 4),
        @('Bias and fairness', 'Has output been tested for bias across user groups?', 4),
        @('Human oversight', 'Is a human accountable for consequential outputs?', 3),
        @('Security', 'Are prompt injection, data leakage and access controls tested?', 5),
        @('Regulatory fit', 'Does the use case fit EU AI Act and sector rules?', 4)
    )
    foreach ($i in $items) {
        $status = 'Pass'
        if ($Project -and $Project.risk -ge $i[2]) { $status = 'Needs action' }
        [pscustomobject]@{ Area = $i[0]; Question = $i[1]; Status = $status }
    }
}

function Get-CoEReview {
    [CmdletBinding()]
    param([Parameter(Mandatory, ValueFromPipeline)]$Project)
    process {
        $high = ($Project.risk_tier -eq 'High')
        $med = ($Project.risk_tier -eq 'Medium')
        $name = $Project.name
        $riskDec = 'Approved'; $riskCond = '-'
        if ($high) { $riskDec = 'Conditional'; $riskCond = 'Quarterly model-risk audit' }
        $legDec = 'Approved'; $legCond = '-'
        if ($high) { $legDec = 'Conditional'; $legCond = 'Contract and IP clause review' }
        elseif ($med) { $legDec = 'Conditional'; $legCond = 'Update privacy notice' }
        $secCond = '-'; if ($high) { $secCond = 'PII masking before prompts' }
        $ethDec = 'Approved'; $ethCond = '-'
        if ($high) { $ethDec = 'Conditional'; $ethCond = 'Human-in-the-loop on every output' }
        [pscustomobject]@{ Project = $name; Reviewer = 'Risk'; Decision = $riskDec; Condition = $riskCond }
        [pscustomobject]@{ Project = $name; Reviewer = 'Legal'; Decision = $legDec; Condition = $legCond }
        [pscustomobject]@{ Project = $name; Reviewer = 'Security'; Decision = 'Approved'; Condition = $secCond }
        [pscustomobject]@{ Project = $name; Reviewer = 'Ethics'; Decision = $ethDec; Condition = $ethCond }
    }
}

function Get-CoESignOffStatus {
    param([Parameter(Mandatory)]$Reviews)
    if (@($Reviews | Where-Object { $_.Decision -ne 'Approved' }).Count -eq 0) { return 'Approved' }
    return 'Conditional'
}

function Show-CoEReviewBoard {
    Write-Host '  WORKFLOW: Intake -> parallel review (Risk | Legal | Security | Ethics) -> CoE decision' -ForegroundColor DarkGray
    foreach ($p in (Get-CoEScoredProject | Sort-Object risk -Descending)) {
        switch ($p.risk_tier) { 'High' { $c = 'Red' } 'Medium' { $c = 'Yellow' } default { $c = 'Green' } }
        $status = Get-CoESignOffStatus @($p | Get-CoEReview)
        Write-Host ('  {0,-26} {1,-6} {2,-45} {3,-11} {4}' -f $p.name, $p.risk_tier, (Get-CoEReviewDepth $p.risk_tier), $status, $p.decision) -ForegroundColor $c
    }
}

function Show-CoESignOff {
    param([string]$ProjectName)
    $scored = Get-CoEScoredProject
    if ($ProjectName) { $p = $scored | Where-Object { $_.name -eq $ProjectName } | Select-Object -First 1 }
    else { $p = $scored | Sort-Object risk -Descending | Select-Object -First 1 }
    if (-not $p) { throw "Project not found: $ProjectName" }
    Write-Host ("  SIGN-OFF RECORD: {0}  [{1} risk]" -f $p.name, $p.risk_tier) -ForegroundColor Yellow
    $p | Get-CoEReview | Format-Table Reviewer, Decision, Condition -AutoSize
    Write-Host '  RISK CHECKLIST' -ForegroundColor Yellow
    Get-CoERiskChecklist $p | Format-Table Area, Status, Question -AutoSize -Wrap
}

Export-ModuleMember -Function Get-CoEReviewDepth, Get-CoERiskChecklist, Get-CoEReview, Get-CoESignOffStatus,
    Show-CoEReviewBoard, Show-CoESignOff
