# Opens the LARIS Enterprise window of the version that runs, or of the newer one that LARIS-Enterprise.exe has just unpacked (-Version).
param([string]$Version = '')
function Get-Rank([string]$v) {  # 2026.0.0.ALPHA, then .BETA, then .RC, then 2026.0.0 itself
    $n = $v -replace '\.[A-Z]+$', ''; while ($n.Split('.').Count -lt 3) { $n += '.0' }
    $s = @{ ALPHA = 0; BETA = 1; RC = 2 }[$v.Split('.')[-1]]; if ($null -eq $s) { $s = 3 }
    [version]"$n.$s"
}
$v = [IO.File]::ReadAllText("$PSScriptRoot\current").Trim()
if ($Version -and (Test-Path "$PSScriptRoot\versions\$Version\unpacked") -and ((Get-Rank $Version) -gt (Get-Rank $v) -or -not (Test-Path "$PSScriptRoot\.installed"))) { $v = $Version }
& "$PSScriptRoot\versions\$v\enterprise\windows\laris-gui.ps1"
