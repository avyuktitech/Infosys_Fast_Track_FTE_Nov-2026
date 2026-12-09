# CoE.People.psm1 - Topic 6.1: structure, roles, steering committee

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')

function Get-CoEMemberScore {
    param([Parameter(Mandatory)]$Member)
    return [int](ConvertTo-CoERounded ((($Member.expertise + $Member.delivery + $Member.collaboration) / 3) * 20))
}

function Get-CoEMember {
    [CmdletBinding()]
    param([string]$Name)
    $members = @(Import-CoEJson 'data/members.json')
    if ($Name) { return @($members | Where-Object { $_.name -like $Name }) }
    return $members
}

function Add-CoEMember {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][string]$Role,
        [string]$Dept = 'AI CoE',
        [string[]]$Skills = @(),
        [switch]$Steering,
        [ValidateRange(1, 5)][int]$Expertise = 4,
        [ValidateRange(1, 5)][int]$Delivery = 4,
        [ValidateRange(1, 5)][int]$Collaboration = 4
    )
    $members = @(Import-CoEJson 'data/members.json')
    if ($members | Where-Object { $_.name -eq $Name }) { throw "Member '$Name' already exists." }
    $nextId = 1
    if ($members.Count -gt 0) { $nextId = ($members | Measure-Object -Property id -Maximum).Maximum + 1 }
    $member = [pscustomobject][ordered]@{
        id            = [int]$nextId
        name          = $Name
        role          = $Role
        dept          = $Dept
        skills        = @($Skills)
        steering      = [bool]$Steering
        expertise     = $Expertise
        delivery      = $Delivery
        collaboration = $Collaboration
        joined        = (Get-Date -Format 'yyyy-MM-dd')
    }
    Save-CoEJson 'data/members.json' ($members + $member)
    $tag = ''
    if ($Steering) { $tag = '[Steering]' }
    Write-Host ('  + Added  {0,-18} {1,-26} score {2,3}/100 {3}' -f $Name, $Role, (Get-CoEMemberScore $member), $tag) -ForegroundColor Green
    return $member
}

function Remove-CoEMember {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Name)
    $members = @(Import-CoEJson 'data/members.json')
    $keep = @($members | Where-Object { $_.name -ne $Name })
    if ($keep.Count -eq $members.Count) { throw "Member '$Name' not found." }
    Save-CoEJson 'data/members.json' $keep
    Write-CoEOk "Removed $Name"
}

function Show-CoETeam {
    Write-Host '  TEAM, ROLES AND SCORES' -ForegroundColor Yellow
    Get-CoEMember | Sort-Object { Get-CoEMemberScore $_ } -Descending |
        Select-Object @{n = 'Id'; e = { $_.id } },
        @{n = 'Name'; e = { $_.name } },
        @{n = 'Role'; e = { $_.role } },
        @{n = 'Dept'; e = { $_.dept } },
        @{n = 'Steering'; e = { if ($_.steering) { 'Yes' } else { '-' } } },
        @{n = 'Score'; e = { Get-CoEMemberScore $_ } },
        @{n = 'Rating'; e = { Get-CoEBar (Get-CoEMemberScore $_) 100 20 } } |
        Format-Table -AutoSize
}

function Show-CoESteering {
    Write-Host '  STEERING COMMITTEE  (approve use case | approve funding | approve model | stop project)' -ForegroundColor Yellow
    foreach ($m in (Get-CoEMember | Where-Object { $_.steering })) {
        Write-Host ('   * {0,-16} {1,-26} {2}' -f $m.name, $m.role, $m.dept) -ForegroundColor White
    }
}

function Get-CoERoleCatalog {
    return [ordered]@{
        'Executive Sponsor'       = 'Owns the AI strategy and budget; chairs the steering committee.'
        'CoE Lead'                = 'Runs the roadmap, intake process and governance cadence.'
        'AI Solution Architect'   = 'Designs reference architectures, model and platform choices.'
        'ML Engineer'             = 'Builds, evaluates and deploys models and prompts.'
        'Prompt Engineer'         = 'Designs prompts, agents and evaluation sets.'
        'Data Engineer'           = 'Prepares trusted data pipelines and quality checks.'
        'FinOps Analyst'          = 'Tracks token consumption, budgets and chargebacks.'
        'Legal Counsel'           = 'Reviews IP, contracts, privacy and regulatory fit.'
        'Security Lead'           = 'Threat models AI systems; PII and access controls.'
        'Ethics and Risk Officer' = 'Bias, fairness, transparency and human oversight.'
        'Business Champion'       = 'Brings use cases and drives adoption in the business unit.'
    }
}

function Show-CoERoles {
    Write-Host '  ROLE RESPONSIBILITIES' -ForegroundColor Yellow
    $catalog = Get-CoERoleCatalog
    $counts = Get-CoEMember | Group-Object -Property role -AsHashTable -AsString
    foreach ($k in $catalog.Keys) {
        $n = 0
        if ($counts -and $counts.ContainsKey($k)) { $n = @($counts[$k]).Count }
        Write-Host ('   {0,-24} ({1}) {2}' -f $k, $n, $catalog[$k]) -ForegroundColor Gray
    }
}

function Show-CoERaci {
    # R = Responsible, A = Accountable, C = Consulted, I = Informed
    $rows = @(
        [pscustomobject]@{ Decision = 'Approve use case';   Sponsor = 'I'; CoELead = 'R'; Steering = 'A'; LegalRisk = 'C'; Business = 'C' }
        [pscustomobject]@{ Decision = 'Approve funding';    Sponsor = 'A'; CoELead = 'R'; Steering = 'C'; LegalRisk = 'I'; Business = 'C' }
        [pscustomobject]@{ Decision = 'Approve model';      Sponsor = 'I'; CoELead = 'R'; Steering = 'A'; LegalRisk = 'C'; Business = 'I' }
        [pscustomobject]@{ Decision = 'Go-live sign-off';   Sponsor = 'I'; CoELead = 'R'; Steering = 'C'; LegalRisk = 'A'; Business = 'C' }
        [pscustomobject]@{ Decision = 'Stop a project';     Sponsor = 'C'; CoELead = 'R'; Steering = 'A'; LegalRisk = 'C'; Business = 'I' }
    )
    Write-Host '  RACI: key CoE decisions' -ForegroundColor Yellow
    $rows | Format-Table -AutoSize
}

Export-ModuleMember -Function Get-CoEMember, Add-CoEMember, Remove-CoEMember, Get-CoEMemberScore,
    Show-CoETeam, Show-CoESteering, Get-CoERoleCatalog, Show-CoERoles, Show-CoERaci
