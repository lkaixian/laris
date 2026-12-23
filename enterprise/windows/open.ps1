# Opens the LARIS Enterprise window of the version that runs, or of the newer one that LARIS-Enterprise.exe has just unpacked (-Version).
param([string]$Version = '')
$v = [IO.File]::ReadAllText("$PSScriptRoot\current").Trim()
if ($Version -and (Test-Path "$PSScriptRoot\versions\$Version\unpacked") -and ([version]$Version -gt [version]$v -or -not (Test-Path "$PSScriptRoot\.installed"))) { $v = $Version }
& "$PSScriptRoot\versions\$v\enterprise\windows\laris-gui.ps1"
