[CmdletBinding()]
param(
    [ValidateSet('Preview', 'Apply', 'Status', 'Clear')]
    [string]$Mode = 'Preview',

    [string]$PredictionCsv,
    [string]$GameExe,
    [string]$KakaoTalkExe,
    [string]$VideoTestExe
)

$ErrorActionPreference = 'Stop'
$store = 'ActiveStore'
$prefix = 'Team9-Classroom-QoS-v1-'
$rules = @{
    game      = @{ Exe = $GameExe;      Dscp = 46; Throttle = $null }
    kakaotalk = @{ Exe = $KakaoTalkExe; Dscp = 46; Throttle = $null }
    youtube   = @{ Exe = $VideoTestExe; Dscp = $null; Throttle = 5000000 }
}
$policyNames = @($rules.Keys | ForEach-Object { $prefix + $_ })

if ($Mode -in 'Preview', 'Apply') {
    if (-not $PredictionCsv) { throw 'Specify -PredictionCsv with a CSV containing a prediction column.' }
    $latest = @(Import-Csv -LiteralPath $PredictionCsv -Encoding UTF8 | Select-Object -Last 2)
    if ($latest.Count -eq 0) { throw 'The prediction CSV has no data rows.' }
    $column = @('prediction', 'predicted') | Where-Object { $_ -in $latest[-1].PSObject.Properties.Name } | Select-Object -First 1
    if (-not $column) {
        throw 'The CSV needs a prediction or predicted column. Labeled capture CSV is for the dashboard only.'
    }
    if ($latest | Where-Object { [string]::IsNullOrWhiteSpace($_.$column) }) {
        throw 'The latest prediction rows must have a non-empty prediction.'
    }

    $app = $latest[-1].$column.Trim().ToLowerInvariant()
    $stable = $latest.Count -eq 2 -and $latest[0].$column.Trim() -eq $app -and
        $latest[0].pcap_filename -eq $latest[1].pcap_filename
    $desired = if ($stable -and $rules.ContainsKey($app)) { $rules[$app] }
    $name = if ($desired) { $prefix + $app }
    $parameters = $null

    if ($desired -and $desired.Exe) {
        if (-not [IO.Path]::IsPathRooted($desired.Exe) -or $desired.Exe -notmatch '^[A-Za-z]:\\') {
            throw 'Pass the full local drive path to the executable (for example C:\Apps\game.exe).'
        }
        $executable = Get-Item -LiteralPath $desired.Exe
        if ($executable -isnot [IO.FileInfo] -or $executable.Extension -ne '.exe') {
            throw 'The application path must point to an existing .exe file.'
        }
        $parameters = @{
            Name                      = $name
            AppPathNameMatchCondition = $executable.FullName
            PolicyStore               = $store
        }
        if ($null -ne $desired.Dscp) { $parameters.DSCPAction = $desired.Dscp }
        if ($null -ne $desired.Throttle) { $parameters.ThrottleRateActionBitsPerSecond = $desired.Throttle }
    }

    $decision = if (-not $stable) { 'Waiting for two matching predictions' }
        elseif (-not $desired) { 'Default policy' }
        elseif (-not $parameters) { 'Matching executable needs configuration' }
        else { 'Matching process policy selected' }

    [pscustomobject]@{
        Mode        = $Mode
        Prediction  = $app
        Decision    = $decision
        Policy      = $name
        Executable  = $(if ($parameters) { $parameters.AppPathNameMatchCondition })
        Dscp        = $(if ($desired) { $desired.Dscp })
        OutboundBps = $(if ($desired) { $desired.Throttle })
    } | Write-Output

    if ($Mode -eq 'Preview') { return }
    if ($desired -and -not $parameters) { throw 'Specify the corresponding executable before applying the policy.' }
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run Apply, Status or Clear from an elevated Windows PowerShell.'
}
Import-Module NetQos

# Serialize changes from two copies of the classroom script.
$mutex = [Threading.Mutex]::new($false, 'Local\Team9-Classroom-QoS-v1')
$locked = $false
try {
    try { $locked = $mutex.WaitOne(5000) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another Team 9 QoS command is running.' }

    $existing = @(Get-NetQosPolicy -PolicyStore $store | Where-Object { $_.Name -in $policyNames })
    if ($Mode -eq 'Status') {
        $existing | Select-Object Name, AppPathName, DSCPValue, ThrottleRate
        return
    }
    if ($Mode -eq 'Apply' -and $parameters) {
        $sameName = $existing | Where-Object Name -eq $name
        if ($sameName) {
            $expectedDscp = if ($null -eq $desired.Dscp) { -1 } else { $desired.Dscp }
            if ($sameName.AppPathName -ne $parameters.AppPathNameMatchCondition -or
                $sameName.DSCPAction -ne $expectedDscp -or
                [uint64]$sameName.ThrottleRateAction -ne [uint64]$desired.Throttle) {
                throw 'The demo policy already exists with different settings. Inspect it with Status and clear it before replacing it.'
            }
        } else {
            New-NetQosPolicy @parameters | Out-Null
        }
    }
    $existing | Where-Object { $Mode -eq 'Clear' -or $_.Name -ne $name } | ForEach-Object {
        Remove-NetQosPolicy -Name $_.Name -PolicyStore $store -Confirm:$false
    }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
