# CoE.Api.psm1 - PowerShell <-> Python bridge (starts python/cli.py serve and calls the REST API)

Import-Module (Join-Path $PSScriptRoot 'CoE.Common.psm1')

$script:ApiProcess = $null
$script:ApiBase = 'http://127.0.0.1:8080'

function Start-CoEApi {
    [CmdletBinding()]
    param([int]$Port = 8080)
    $py = Get-CoEPython
    if (-not $py) { Write-CoEWarn 'Python not found on PATH. Install Python 3.9+ to use the API.'; return $false }
    $script:ApiBase = "http://127.0.0.1:$Port"
    $cli = Get-CoEPath 'python/cli.py'
    $extra = @{}
    if ($PSVersionTable.PSEdition -eq 'Desktop' -or $IsWindows) { $extra['WindowStyle'] = 'Hidden' }
    $script:ApiProcess = Start-Process -FilePath $py -ArgumentList @("`"$cli`"", 'serve', '--port', "$Port") -PassThru @extra
    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Milliseconds 300
        try { $h = Invoke-RestMethod -Uri "$script:ApiBase/health" -TimeoutSec 2; if ($h.status -eq 'ok') { Write-CoEOk "API running at $script:ApiBase (PID $($script:ApiProcess.Id))"; return $true } } catch { }
    }
    Write-CoEWarn 'API did not respond in time.'
    return $false
}

function Stop-CoEApi {
    if ($script:ApiProcess -and -not $script:ApiProcess.HasExited) {
        Stop-Process -Id $script:ApiProcess.Id -Force
        Write-CoEOk 'API stopped.'
    }
    $script:ApiProcess = $null
}

function Invoke-CoEApi {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Path,
        [ValidateSet('GET', 'POST')][string]$Method = 'GET',
        $Body
    )
    $uri = "$script:ApiBase$Path"
    if ($Method -eq 'POST') {
        $json = ConvertTo-Json -InputObject $Body -Depth 6
        return Invoke-RestMethod -Uri $uri -Method Post -Body $json -ContentType 'application/json'
    }
    return Invoke-RestMethod -Uri $uri -Method Get
}

function Add-CoEMemberViaApi {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string]$Role, [string]$Dept = 'AI CoE', [string[]]$Skills = @(), [switch]$Steering)
    $m = Invoke-CoEApi -Path '/api/members' -Method POST -Body @{ name = $Name; role = $Role; dept = $Dept; skills = @($Skills); steering = [bool]$Steering }
    Write-CoEOk ("API added #{0} {1} ({2}) score {3}/100" -f $m.id, $m.name, $m.role, $m.score)
    return $m
}

function Show-CoEApiDemo {
    Write-Host '  GET /health' -ForegroundColor Yellow
    (Invoke-CoEApi '/health') | Format-List
    Write-Host '  GET /api/projects (top 3 by score)' -ForegroundColor Yellow
    (Invoke-CoEApi '/api/projects') | Sort-Object weighted -Descending | Select-Object -First 3 name, weighted, quadrant, decision | Format-Table -AutoSize
    Write-Host '  GET /api/budget (alerts)' -ForegroundColor Yellow
    (Invoke-CoEApi '/api/budget').projects | Where-Object { $_.level -in 'BREACH', 'WARNING', 'WATCH' } | Select-Object project, level, @{n = 'used %'; e = { [math]::Round($_.pct * 100) } } | Format-Table -AutoSize
}

Export-ModuleMember -Function Start-CoEApi, Stop-CoEApi, Invoke-CoEApi, Add-CoEMemberViaApi, Show-CoEApiDemo
