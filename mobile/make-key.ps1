# Makes the key that every published LARIS Android app is signed with. Run it once, on the computer that builds the app:
#   powershell -ExecutionPolicy Bypass -File mobile\make-key.ps1
# Android installs an update only if it is signed with the same key, so losing it means every phone must remove the app and pair again.
param([string]$dir = (Join-Path $HOME '.laris'))
$ErrorActionPreference = 'Stop'
$props = Join-Path $PSScriptRoot 'android\key.properties'
$store = Join-Path $dir 'laris-android.jks'
if ((Test-Path $props) -or (Test-Path $store)) { throw "There is a key already ($store). Nothing was changed." }
$tool = @("$env:JAVA_HOME\bin\keytool.exe", 'D:\Android Studio\jbr\bin\keytool.exe', "$env:ProgramFiles\Android\Android Studio\jbr\bin\keytool.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $tool) { throw 'keytool was not found. Set JAVA_HOME to the jbr folder inside Android Studio.' }
$b = New-Object byte[] 24
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
$env:LARIS_KEY_PW = -join ($b | ForEach-Object { $_.ToString('x2') })
New-Item -ItemType Directory -Force $dir | Out-Null
try {
    # the password goes through the environment, so it is in no command line and not on the screen; keytool writes its progress to stderr
    $ErrorActionPreference = 'Continue'
    & $tool -genkeypair -keystore $store -storetype PKCS12 -alias laris -keyalg RSA -keysize 4096 -validity 10950 -dname 'CN=LARIS, O=SPARK SURGE, C=MY' -storepass:env LARIS_KEY_PW 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'keytool could not make the key.' }
    $ErrorActionPreference = 'Stop'
    [IO.File]::WriteAllText($props, "storeFile=$($store -replace '\\', '/')`nkeyAlias=laris`nstorePassword=$env:LARIS_KEY_PW`n")
} finally { Remove-Item Env:LARIS_KEY_PW }
foreach ($f in $store, $props) { icacls $f /inheritance:r /grant:r "$($env:USERNAME):F" | Out-Null }
Write-Host "Done. Two files, both needed and both secret:`n  $store`n  $props`nCopy them to a safe place that is not this computer. They are not in git, and must never be."
