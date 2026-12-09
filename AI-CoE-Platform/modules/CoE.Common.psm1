# CoE.Common.psm1 - shared helpers (paths, JSON IO, console UI, rounding)

$script:CoEPause = $false
$script:CoEPalette = @('#2563eb','#7c3aed','#db2777','#ea580c','#059669','#0891b2','#ca8a04','#4f46e5','#be123c','#0d9488')

function Get-CoERoot {
    if ($env:COE_ROOT) { return $env:COE_ROOT }
    return (Split-Path -Parent $PSScriptRoot)
}

function Get-CoEPath {
    param([Parameter(Mandatory)][string]$Relative)
    return (Join-Path (Get-CoERoot) $Relative)
}

function Import-CoEJson {
    # Lists are returned enumerated; wrap the call in @() to force an array.
    param([Parameter(Mandatory)][string]$Relative)
    $path = Get-CoEPath $Relative
    if (-not (Test-Path $path)) { throw "File not found: $path" }
    $raw = Get-Content -Path $path -Raw -Encoding UTF8
    return (ConvertFrom-Json -InputObject $raw)
}

function Save-CoEJson {
    param([Parameter(Mandatory)][string]$Relative, [Parameter(Mandatory)]$Data)
    $path = Get-CoEPath $Relative
    $json = ConvertTo-Json -InputObject @($Data) -Depth 8
    Set-Content -Path $path -Value $json -Encoding UTF8
}

function Get-CoEConfig { return (Import-CoEJson 'config/coe-config.json') }

function ConvertTo-CoERounded {
    param([double]$Value, [int]$Digits = 0)
    return [math]::Round($Value, $Digits, [MidpointRounding]::AwayFromZero)
}

function Get-CoEInitials {
    param([string]$Name)
    $parts = @($Name -split '\s+' | Where-Object { $_ })
    return (($parts | Select-Object -First 2 | ForEach-Object { $_.Substring(0, 1).ToUpper() }) -join '')
}

function Get-CoEMemberColor {
    param([int]$Id)
    return $script:CoEPalette[($Id - 1) % $script:CoEPalette.Count]
}

function ConvertTo-CoEHtml {
    param([object]$Text)
    return [System.Net.WebUtility]::HtmlEncode([string]$Text)
}

function Get-CoEBar {
    param([double]$Value, [double]$Max = 100, [int]$Width = 20)
    $n = [int](ConvertTo-CoERounded (($Value / $Max) * $Width))
    if ($n -lt 0) { $n = 0 }
    if ($n -gt $Width) { $n = $Width }
    $block = [string][char]0x2588
    return ($block * $n) + ('.' * ($Width - $n))
}

function Format-CoEMoney {
    param([double]$Value)
    return ('{0:N0}' -f $Value)
}

function Set-CoEPause { param([bool]$Enabled) $script:CoEPause = $Enabled }

function Wait-CoEStep {
    if ($script:CoEPause) { [void](Read-Host "`n  [Enter] to continue") }
    else { Start-Sleep -Milliseconds 400 }
}

function Write-CoESection {
    param([Parameter(Mandatory)][string]$Title)
    Write-Host ''
    Write-Host ('=' * 78) -ForegroundColor DarkCyan
    Write-Host "  $Title" -ForegroundColor Cyan
    Write-Host ('=' * 78) -ForegroundColor DarkCyan
}

function Write-CoEOk   { param([string]$Message) Write-Host "  [OK]   $Message" -ForegroundColor Green }
function Write-CoEInfo { param([string]$Message) Write-Host "  [..]   $Message" -ForegroundColor Gray }
function Write-CoEWarn { param([string]$Message) Write-Host "  [!!]   $Message" -ForegroundColor Yellow }

function Get-CoEPython {
    foreach ($name in 'python', 'python3', 'py') {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    return $null
}

Export-ModuleMember -Function *
