# LARIS Enterprise for Windows with Docker Desktop: install, check, change, update, back up and remove your own LARIS server (docs/ENTERPRISE.md).
#   powershell -ExecutionPolicy Bypass -File enterprise\laris.ps1 help
# The same commands as enterprise/laris.sh. The window (enterprise/windows/laris-gui.ps1) runs this file for everything it does.
# Works in Windows PowerShell 5.1 and PowerShell 7. Keep this file plain ASCII: 5.1 reads a file without a BOM in the local code page.
param(
    [Parameter(Position = 0)][string]$Command = 'help',
    [Parameter(Position = 1)][string]$A1 = '',
    [Parameter(Position = 2)][string]$A2 = '',
    [Parameter(Position = 3)][string]$A3 = '',
    [string]$Domain = '', [switch]$NoTls, [string]$PublicKey = '', [string]$PublicKeyFile = '',
    [string]$CloudUrl = 'https://larisniaga.com', [switch]$Offline,
    [string]$Business = '', [string]$OwnerName = '', [string]$OwnerUser = 'owner', [string]$OwnerEmail = '', [string]$Owner = '',
    [string]$Sig = '', [string]$ConfirmWord = '',
    [string]$Path = '', [string[]]$At = @(), [string[]]$Days = @(), [string[]]$What = @(), [string]$Keep = '', [string]$Name = '', [string]$Move = '', [switch]$On, [switch]$Off,  # places, ai
    [string]$Url = '', [string]$Text = '', [string]$Photo = '', [string]$Voice = '', [string]$Limit = '', [string]$Warn = '', [switch]$Anyway, [switch]$AskKey,  # ai
    [string]$Number = '', [string]$Bot = '',  # chats, limits
    [string]$Cores = '', [string]$Memory = '', [string]$Disk = '', [string]$To = '',  # limits, with -At
    [switch]$Yes, [switch]$Force, [switch]$Json, [switch]$Bundle, [switch]$List, [switch]$NoFollow, [switch]$WithData, [switch]$KeepData, [switch]$Purge, [switch]$AddPath, [switch]$Signin
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $Root '.env'
$Prev = Join-Path $Root '.previous'
$DoneFile = Join-Path $Root '.installed'  # written when an install has finished, so a half-finished one can be told apart and continued
$OnWindows = $env:OS -eq 'Windows_NT'
$Tar = if ($OnWindows) { Join-Path $env:SystemRoot 'System32\tar.exe' } else { 'tar' }  # not the tar of Git for Windows: it reads C: as a computer name
$Tool = 'laris.ps1'
$Local = 'http://127.0.0.1:5000'
$CodeDirs = 'src', 'db', 'scripts', 'web', 'config', 'docs', 'knowledge', 'enterprise'  # replaced by an update; data, .env and backups are never touched
$CodeFiles = 'Dockerfile', 'docker-compose.yml', '.dockerignore', 'VERSION', 'requirements.txt', 'run.sh'
$SecretName = 'KEY|PASSWORD|TOKEN|SECRET'
$Utf8 = New-Object System.Text.UTF8Encoding $false

function Say([string]$t = '') { Write-Host $t }
function Ok([string]$t) { Write-Host $t -ForegroundColor Green }
function Warn([string]$t) { Write-Host $t -ForegroundColor Yellow }
function Step([string]$t) { Write-Host "== $t" }  # the window shows these lines as the current step
function Die([string]$t) { throw "LARIS: $t" }

function Ask([string]$q, [string]$default = '') {
    if ($Yes -or [Console]::IsInputRedirected) { return $default }
    $a = Read-Host "$q [$default]"
    if ($a) { $a } else { $default }
}
function Confirm-Yes([string]$q) { $Yes -or ((Read-Host "$q (y/N)") -match '^[Yy]$') }
function Assert-Typed([string]$word, [string]$what) {  # -Yes does not skip a destructive step: it needs -ConfirmWord too
    if ($ConfirmWord -eq $word) { return }
    if ($Yes -or [Console]::IsInputRedirected) { Die "$what This needs -ConfirmWord $word." }
    if ((Read-Host "$what Type `"$word`" to go on") -ne $word) { Die 'Cancelled, nothing changed.' }
}

# ---------------------------------------------------------------- docker
# Backup times follow the clock of this computer, unless LARIS_TZ in .env says otherwise. Windows has its own names for time zones, so this is the distance to UTC, whose sign is the other way round here.
# ponytail: the distance of now. After summer time begins or ends it is right again with the next start, update or saved setting
function Set-Clock { if (-not $env:LARIS_TZ -and -not (Get-Setting 'LARIS_TZ')) { $o = [TimeZoneInfo]::Local.GetUtcOffset([DateTime]::Now); $env:LARIS_TZ = 'OWN{0}{1:00}:{2:00}' -f $(if ($o -lt [TimeSpan]::Zero) { '+' } else { '-' }), [Math]::Abs($o.Hours), [Math]::Abs($o.Minutes) } }
function Dc { & docker compose @args }
function DcOk { Set-Clock; $ErrorActionPreference = 'Continue'; & docker compose @args | Out-Host; $LASTEXITCODE -eq 0 }
function DcQuiet { $ErrorActionPreference = 'Continue'; & docker compose @args 2>$null | Out-Null; $LASTEXITCODE -eq 0 }
function DockerQuiet { $ErrorActionPreference = 'Continue'; & docker @args 2>$null | Out-Null; $LASTEXITCODE -eq 0 }
function DockerText { $ErrorActionPreference = 'Continue'; (& docker @args 2>$null | Out-String).Trim() }
# Run something inside a running part of LARIS. Not `docker compose exec`: that also attaches the input, which nothing here needs and the window does not have.
# The first argument is the service; -e NAME hands over one environment variable.
function Get-Box([string]$service) {
    $ErrorActionPreference = 'Continue'
    $id = @(& docker compose ps -q $service 2>$null)[0]
    if (-not $id) { Die "The $service service is not running. Run: $Tool start" }
    $id
}
function Invoke-In([string]$service, [string[]]$a) {
    $ErrorActionPreference = 'Continue'
    $id = Get-Box $service
    if ($a[0] -eq '-e') { $rest = $a[2..($a.Count - 1)]; & docker exec -e $a[1] $id @rest } else { & docker exec $id @a }
}
function Box([string]$service) { Invoke-In $service $args }
function BoxOk([string]$service) { Invoke-In $service $args | Out-Host; $LASTEXITCODE -eq 0 }
function BoxQuiet([string]$service) { $ErrorActionPreference = 'Continue'; Invoke-In $service $args 2>$null | Out-Null; $LASTEXITCODE -eq 0 }
function Add-DockerPath {  # Docker Desktop installed after this window was opened is not on its PATH yet
    if (-not $OnWindows -or (Get-Command docker -ErrorAction SilentlyContinue)) { return }
    $bin = Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin'
    if (Test-Path (Join-Path $bin 'docker.exe')) { $env:PATH += ";$bin" }
}

# ---------------------------------------------------------------- settings in .env (one KEY='value' per line)
function Protect-Path([string]$p) {  # readable by you, SYSTEM and administrators only
    if ($OnWindows) {
        $me = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $f = if (Test-Path $p -PathType Container) { '(OI)(CI)F' } else { 'F' }
        & icacls.exe $p /inheritance:r /grant:r "*${me}:$f" "*S-1-5-18:$f" "*S-1-5-32-544:$f" /q | Out-Null
        if ($LASTEXITCODE) { Die "could not restrict who may read $p" }
    } else { & chmod $(if (Test-Path $p -PathType Container) { '700' } else { '600' }) $p }
}
function Read-EnvLines { if (Test-Path $EnvFile) { [IO.File]::ReadAllLines($EnvFile) } }
function Write-EnvLines([string[]]$lines) {
    $tmp = "$EnvFile.new"
    [IO.File]::WriteAllText($tmp, '')
    Protect-Path $tmp  # before anything secret is in it
    [IO.File]::WriteAllText($tmp, (($lines -join "`n") + "`n"), $Utf8)
    Move-Item -LiteralPath $tmp -Destination $EnvFile -Force
}
function Get-Setting([string]$name) {
    foreach ($l in @(Read-EnvLines)) { if ($l -clike "$name=*") { return ($l.Substring($name.Length + 1) -replace "^'|'$", '') } }
    ''
}
function Set-Setting([string]$name, [string]$value) {
    if ($name -cnotmatch '^[A-Z][A-Z0-9_]*$') { Die "a setting name is capital letters, digits and underscores: $name" }
    if ($value -match "['\r\n]") { Die 'a setting cannot contain a single quote or a line break' }
    $line = "$name='$value'"; $done = $false
    $out = @(foreach ($l in @(Read-EnvLines)) { if ($l -clike "$name=*") { if (-not $done) { $line; $done = $true } } else { $l } })
    if (-not $done) { $out += $line }
    Write-EnvLines $out
}
function Remove-Setting([string]$name) { if (Test-Path $EnvFile) { Write-EnvLines @(@(Read-EnvLines) | Where-Object { $_ -cnotlike "$name=*" }) } }
function New-Secret {
    $b = New-Object byte[] 24
    $r = [Security.Cryptography.RandomNumberGenerator]::Create(); $r.GetBytes($b); $r.Dispose()
    -join ($b | ForEach-Object { $_.ToString('x2') })
}
function Set-SecretOnce([string]$name, [string]$value) { if (-not (Get-Setting $name)) { Set-Setting $name $value } }  # a new password would lock out a database that already exists

# ---------------------------------------------------------------- checks
function Test-Url([string]$url, [int]$seconds = 5) {
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $q = [Net.WebRequest]::Create($url); $q.Timeout = $seconds * 1000
        if ($url.StartsWith($Local)) { $q.Proxy = $null }
        $a = $q.GetResponse(); $a.Close(); $true
    } catch { $false }
}
function Test-PortFree([int]$port) {
    $c = New-Object Net.Sockets.TcpClient
    try { -not ($c.ConnectAsync('127.0.0.1', $port).Wait(700) -and $c.Connected) } catch { $true } finally { $c.Dispose() }
}
function Test-Installed { Test-Path $EnvFile }
function Assert-Installed { if (-not (Test-Installed)) { Die "LARIS is not installed here yet. Run: $Tool install" } }
function Get-Rank([string]$v) {  # 2026.0.0.ALPHA, then .BETA, then .RC, then 2026.0.0 itself
    $n = $v -replace '\.[A-Z]+$', ''; while ($n.Split('.').Count -lt 3) { $n += '.0' }
    $s = @{ ALPHA = 0; BETA = 1; RC = 2 }[$v.Split('.')[-1]]; if ($null -eq $s) { $s = 3 }
    [version]"$n.$s"
}
function Get-LarisVersion { $f = Join-Path $Root 'VERSION'; if (Test-Path $f) { (Get-Content $f -TotalCount 1).Trim() } else { 'unknown' } }
function Get-PublicUrl { $d = Get-Setting 'DOMAIN'; if (-not $d) { $d = Get-Setting 'ANYWHERE' }; if ($d) { "https://$d" } else { $Local } }
function Get-FreeGB { [math]::Round((New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Root))).AvailableFreeSpace / 1GB, 1) }
function New-Check([string]$level, [string]$name, [string]$message, [string]$fix = '', [string]$action = '') {
    [pscustomobject]@{ level = $level; name = $name; message = $message; fix = $fix; action = $action }
}
function Get-HostChecks {
    Add-DockerPath
    $up = $false
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        New-Check FAIL 'Docker' 'Docker Desktop is not installed.' 'Install Docker Desktop, start it once, then check again.' 'get-docker'
    } elseif (-not (DockerQuiet compose version)) {
        New-Check FAIL 'Docker' 'This Docker has no Compose plugin.' 'Update Docker Desktop to a current version.' 'get-docker'
    } else {
        $os = DockerText info --format '{{.OSType}}'
        if (-not $os) { New-Check FAIL 'Docker' 'Docker is installed but not running.' 'Start Docker Desktop and wait until it says it is running.' 'start-docker' }
        elseif ($os -ne 'linux') { New-Check FAIL 'Docker' 'Docker is set to Windows containers.' 'Right-click the Docker icon near the clock and choose "Switch to Linux containers".' }
        else { $up = $true; New-Check PASS 'Docker' 'Docker is running.' }
    }
    $gb = Get-FreeGB
    if ($gb -lt 5) { New-Check FAIL 'Disk' "Only $gb GB free on this disk." 'Free at least 5 GB: LARIS keeps its backups here.' }
    else { New-Check PASS 'Disk' "$gb GB free." }
    if ($up) {
        $mem = [math]::Round([double](DockerText info --format '{{.MemTotal}}') / 1GB, 1)
        if ($mem -lt 1.4) { New-Check WARN 'Memory' "Docker may use only $mem GB of memory." 'LARIS will be slow. 2 GB or more is better (Docker Desktop, Settings, Resources).' }
        else { New-Check PASS 'Memory' "Docker may use $mem GB of memory." }
    }
    if (-not (Test-Installed) -and -not (Test-PortFree 5000)) {
        New-Check FAIL 'Port 5000' 'Another program on this computer already uses port 5000.' 'Close that program, or stop the other LARIS on this computer, then check again.'
    }
    if ($OnWindows -and -not (Test-Path $Tar)) { New-Check FAIL 'Windows' 'This Windows is too old: tar.exe is missing.' 'Windows 10 version 1809 or later is needed.' }
}
function Assert-Host {
    foreach ($c in @(Get-HostChecks)) {
        if ($c.level -eq 'FAIL') { Die "$($c.message) $($c.fix)" }
        if ($c.level -eq 'WARN') { Warn "$($c.message) $($c.fix)" }
    }
}
function Wait-Ready([int]$seconds = 300) {
    Say 'Waiting for LARIS to answer...'
    $end = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $end) { if (Test-Url "$Local/ready" 4) { return $true }; Start-Sleep 3 }
    $false
}
function Show-Ready([string]$good, [int]$seconds = 240) { if (Wait-Ready $seconds) { Ok $good } else { Die "LARIS is not answering yet. Run: $Tool doctor" } }

# ---------------------------------------------------------------- install
function Assert-Domain([string]$d) { if ($d -notmatch '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$') { Die 'That web address is not valid: only letters, digits, dots and hyphens, with no https:// in front.' } }
function Set-Address([string]$d) {
    if ($d) { Set-Setting 'DOMAIN' $d; Set-Setting 'COMPOSE_PROFILES' 'tls'; Set-Setting 'APP_PUBLIC_URL' "https://$d" }
    else { Remove-Setting 'DOMAIN'; Remove-Setting 'COMPOSE_PROFILES'; Set-Setting 'APP_PUBLIC_URL' $Local }
}
function Invoke-Install {
    # the window passes names through the environment: any alphabet, and no quoting on the way
    if (-not $Business) { $Business = $env:LARIS_BUSINESS }
    if (-not $OwnerName) { $OwnerName = $env:LARIS_OWNER_NAME }
    Step '1/5 Checking this computer'
    Assert-Host
    if ((Test-Installed) -and -not $Force) { Die "LARIS is already installed here (.env exists). To change a setting: $Tool config set NAME value. To finish an install that stopped halfway, add -Force." }
    if (Test-Path $DoneFile) { Die "LARIS is already installed here. Start it with: $Tool start" }

    if ($Signin -or -not ($OwnerEmail -or (Get-Account) -or $Offline -or $Yes -or [Console]::IsInputRedirected)) {
        Say 'Sign in with your LARIS account, and the rest is filled in.'
        if ($Signin -or (Read-Host 'Open the browser? (Y/n)') -match '^([Yy].*)?$') { try { Invoke-Signin $CloudUrl } catch { Warn ("$_" -replace '^LARIS: ', ''); Say 'Going on without signing in.' } }
    }
    $me = Get-Account
    if ($OwnerEmail -and "$($me.email)" -ne $OwnerEmail.Trim()) { $me = $null }  # that sign-in was somebody else's
    if ($me) { if (-not $OwnerEmail) { $OwnerEmail = $me.email }; if (-not $Business) { $Business = $me.business }; if (-not $OwnerName) { $OwnerName = $me.name } }
    $licence = if ($env:LARIS_LICENCE_KEY) { $env:LARIS_LICENCE_KEY -replace '\s', '' } else { "$($me.key)" }
    $shipped = Join-Path $PSScriptRoot 'license_public.key'
    if (-not $PublicKey -and $PublicKeyFile) { $PublicKey = [IO.File]::ReadAllText($PublicKeyFile) }
    if (-not $PublicKey -and (Test-Path $shipped)) { $PublicKey = [IO.File]::ReadAllText($shipped) }
    if (-not $PublicKey) { $PublicKey = "$($me.public_key)" }
    if (-not $PublicKey) { $PublicKey = Ask 'Licence public key (the text we sent with your licence)' }
    $PublicKey = $PublicKey -replace '\s', ''
    if ($PublicKey -notmatch '^[A-Za-z0-9+/]{43}=$') { Die 'A licence public key is needed (44 characters ending in =). Pass -PublicKey <text> or -PublicKeyFile <file>. No licence yet? Ask us: https://larisniaga.com/#/enterprise/ask or larisniagaofficial@gmail.com' }

    if (-not $NoTls -and -not $Domain) { $Domain = Ask 'Web address for LARIS, for example laris.yourcompany.com (empty = this computer only, no HTTPS)' }
    if ($NoTls) { $Domain = '' }
    if ($Domain) {
        Assert-Domain $Domain
        foreach ($p in 80, 443) { if (-not (Test-PortFree $p)) { Die "Port $p is used by another program (often IIS). HTTPS needs ports 80 and 443: stop that program first." } }
    }
    if (-not $Business) { $Business = Ask 'Business name' 'My Business' }
    if (-not $OwnerName) { $OwnerName = Ask "Owner's name" 'Owner' }
    if (-not $OwnerEmail) { $OwnerEmail = Ask "Owner's email (the address your licence key was issued to)" }
    if ($OwnerEmail -notmatch '^[^@\s"]+@[^@\s"]+\.[^@\s"]+$') { Die "The licence is bound to the owner's email, so a valid address is needed (-OwnerEmail)." }
    foreach ($v in $Business, $OwnerName, $OwnerUser) { if ($v -match '["\r\n]' -or $v -match '\\$' -or $v -match '^-') { Die 'Names cannot contain a double quote, start with a hyphen or end with a backslash.' } }
    if (-not $Offline -and $CloudUrl -notmatch '^https://[A-Za-z0-9.-]+(:[0-9]+)?$') { Die 'The licence service address must start with https:// and have no path.' }

    Step '2/5 Saving settings'
    Set-SecretOnce 'POSTGRES_PASSWORD' (New-Secret)
    Set-SecretOnce 'LARIS_APP_PASSWORD' (New-Secret)
    Set-SecretOnce 'SECRET_KEY' ((New-Secret) + (New-Secret))
    Set-Setting 'LICENSE_PUBLIC_KEY' $PublicKey
    Set-Setting 'SCHEDULER' '1'
    Set-Setting 'TRUST_PROXY' '1'
    Set-Setting 'SIGNUP_OFF' '1'  # nobody can create a business on your server by themselves: people join by invitation from the owner
    Set-Address $Domain
    if ($Offline) { Remove-Setting 'LARIS_CLOUD_URL' } else { Set-Setting 'LARIS_CLOUD_URL' $CloudUrl }
    foreach ($d in 'backups', 'backup-config', 'downloads') { New-Item -ItemType Directory -Force (Join-Path $Root $d) | Out-Null }
    Protect-Path (Join-Path $Root 'backup-config')
    if ($OnWindows) { Protect-Path (Join-Path $Root 'backups') }  # customer data; on Linux the containers set their own rights here
    Ok 'Settings saved in .env (readable by you and administrators only).'

    Step '3/5 Building LARIS (several minutes the first time)'
    if (-not (DcOk build --pull app backup db)) { Die 'The build failed: the lines above say why. A lost internet connection is the usual cause; try again.' }
    Step '4/5 Starting LARIS'
    if (-not (DcOk up -d)) { Die 'LARIS could not be started: the lines above say why.' }
    if (-not (Wait-Ready 420)) { Die "LARIS did not become ready in time. Run: $Tool logs app" }

    Step '5/5 Creating the owner and a first backup'
    $given = $env:LARIS_OWNER_PASSWORD  # the window makes the password itself, so it never appears in the log
    $pw = if ($given) { $given } else { New-Secret }
    $env:FIRST_OWNER_PASSWORD = $pw
    $made = BoxOk app -e FIRST_OWNER_PASSWORD python scripts/first_owner.py $Business $OwnerName $OwnerUser --email $OwnerEmail
    $env:FIRST_OWNER_PASSWORD = $null
    if (-not $made) { Die 'The first owner could not be created: see the message above.' }
    [IO.File]::WriteAllText($DoneFile, (Get-LarisVersion))
    $used = $false
    if ($licence) { try { $Owner = ''; Use-Licence $licence; $used = $true; [void](Wait-Ready 120) } catch { Warn "The licence was not put in: $("$_" -replace '^LARIS: ', '')" } }  # LARIS is installed all the same
    if (BoxQuiet backup bash /backup.sh /backups) { Ok 'First backup taken.' } else { Warn "The first backup did not run: $Tool logs backup" }

    Ok 'LARIS is running.'
    Say ''
    Say "Open:      $(Get-PublicUrl)"
    if (-not $given) { Say "Sign in:   user name $OwnerUser   password $pw   (shown once: change it under Account, and keep it safe)" }
    Say ''
    Say 'Next:'
    if ($used) { Say '  1. Sign in. Your licence is in use already.' } else { Say "  1. $Tool signin   (fetches your licence from your LARIS account)  or sign in to LARIS, open Licence and paste the key (it is bound to $OwnerEmail)." }
    Say "  2. $Tool ai cloud     (AI features through LARIS Cloud, after the key is activated), or another service: $Tool help"
    Say "  3. $Tool places       (a second place for backups, on another disk or online: strongly recommended)"
    Say "  4. $Tool doctor       (checks everything and says how to fix what is wrong)"
    if (-not $AddPath -and -not $Yes -and $OnWindows -and -not [Console]::IsInputRedirected -and -not (Test-OnPath)) {
        Say ''; Say 'Add the laris command to your PATH?'; Say $PathText
        $script:AddPath = (Read-Host 'Add it? (Y/n)') -match '^([Yy].*)?$'
    }
    if ($AddPath) { Set-OnPath $true; Ok 'The laris command is ready: open a new command window and type  laris help' }
    if ($Domain) { Say "  HTTPS needs $Domain to point at this computer and ports 80 and 443 to reach it (router and Windows Firewall)." }
}

# ---------------------------------------------------------------- everyday
function Get-Running { $ErrorActionPreference = 'Continue'; @(& docker compose ps --status running --services 2>$null) }
function Get-Whose {  # whose LARIS this is; nothing while the database is off
    try { (Box db psql -U laris -d laris -Atc ([IO.File]::ReadAllText((Join-Path $Root 'scripts/whose.sql')) -replace '\s+', ' ') | Out-String).Trim() | ConvertFrom-Json } catch { $null }
}
# Signing in with a LARIS account (src/api/installer.py on our website): the person allows it in the browser, and this file gets what it needs, once.
$AccountFile = Join-Path $Root '.env.account'  # until the licence is in use; never in git nor in the images (.env.*)
function Get-Account { if (Test-Path $AccountFile) { try { [IO.File]::ReadAllText($AccountFile) | ConvertFrom-Json } catch { } } }
function Get-SiteAnswer([string]$base, [string]$path, $body) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $r = Invoke-WebRequest "$base/api/cloud/signin$path" -Method Post -UseBasicParsing -ContentType 'application/json' -Body ([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -Compress $body))) -TimeoutSec 20
    [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json  # 5.1 would read it in the local code page
}
function Invoke-Signin([string]$base = '') {
    if (-not $base) { $base = "$(Get-Setting 'LARIS_CLOUD_URL')" }; if (-not $base) { $base = $CloudUrl }
    if ($base -notmatch '^(https://[A-Za-z0-9.-]+|http://(127\.0\.0\.1|localhost))(:[0-9]+)?$') { Die 'The licence service address must start with https:// and have no path.' }
    try { $d = Get-SiteAnswer $base '' @{ computer = "$([Environment]::MachineName)"; system = $(if ($OnWindows) { 'Windows, with Docker' } else { 'Linux' }) } }
    catch { if ($_.Exception.Response) { Die 'The LARIS website cannot do this yet. Use the licence key from our email instead.' } else { Die 'The LARIS website could not be reached. Is this computer online?' } }
    if ("$($d.url)" -cnotmatch '^https?://[A-Za-z0-9.:-]+/#/installer\?code=[A-Z]{4}-[A-Z]{4}$') { Die 'The LARIS website gave an address that is not ours. Nothing was opened.' }
    Say "OPEN $($d.url)"
    Say "Your browser shows the code $($d.code). Sign in or register there, then press Allow."
    if (-not $Json -and $OnWindows) { Start-Process $d.url }
    $end = (Get-Date).AddSeconds([int]$d.seconds); $got = $null
    while ((Get-Date) -lt $end) {
        Start-Sleep ([math]::Max(2, [int]$d.every))
        try { $got = Get-SiteAnswer $base '/answer' @{ device = $d.device } } catch { continue }  # the connection was away for a moment
        if ($got.state -eq 'refused') { Die 'You pressed No in the browser, so nothing was changed.' }
        if ($got.state -ne 'waiting') { break }
    }
    if ("$($got.state)" -ne 'done') { Die 'Nobody pressed Allow in time. Press Sign in again.' }
    [IO.File]::WriteAllText($AccountFile, '', $Utf8); Protect-Path $AccountFile; [IO.File]::WriteAllText($AccountFile, (ConvertTo-Json -Compress $got), $Utf8)
    if ($Json) { Say "SIGNED $(ConvertTo-Json -Compress ([ordered]@{ email = $got.email; name = $got.name; business = $got.business; plan = $got.plan; seats = $got.seats; until = $got.until; found = [bool]$got.key }))" }
    Say "Signed in as $($got.name) ($($got.email))."
    $there = Test-Path $DoneFile
    if (-not $got.key) {
        Say "No licence key found for $($got.email). Ask us for one: https://larisniaga.com/#/enterprise/ask"
        if ($there) { Remove-Item $AccountFile -Force }
        return
    }
    Say "Licence found: $($got.plan), $($got.seats) people$(if ($got.until) { ", until $($got.until)" })."
    if ($there) { Use-Licence $got.key }
}
function Invoke-Licence {  # another key, and with -Owner another address for that owner
    Assert-Installed
    $key = if ($A1) { $A1 } elseif ($env:LARIS_VALUE) { $env:LARIS_VALUE } elseif ($Owner) { (Get-Account).key }  # with -Owner: the key of the sign-in just now
    if (-not $key) {
        $w = Get-Whose
        Say $(if ($w) { "This LARIS belongs to $($w.text)" } else { 'Start LARIS once, then ask again.' })
        Say "Another licence or another account: $Tool signin   or   $Tool licence KEY"
        return
    }
    Use-Licence $key
}
function Use-Licence([string]$key) {
    $d = Get-Setting 'ANYWHERE'  # that address was given to the key in use, and only that key can give it back
    if ($d) { Die "The address $d belongs to the licence in use now. First: $Tool anywhere off. Then change the licence, and turn the address on again." }
    $env:LARIS_LICENCE_KEY = $key
    $got = @(if ($Owner) { Box app -e LARIS_LICENCE_KEY python scripts/licence.py use $Owner } else { Box app -e LARIS_LICENCE_KEY python scripts/licence.py use })
    $env:LARIS_LICENCE_KEY = $null
    $last = "$(if ($got) { $got[-1] } else { 'LARIS did not answer. Is it running?' })"
    if (-not $got -or $last -like 'ERROR: *') { Die ($last -replace '^ERROR: ', '') }
    Remove-Item $AccountFile -Force -ErrorAction SilentlyContinue
    if ("$(Get-Setting 'ILMU_BASE_URL')" -like '*/api/cloud/v1') { Set-Setting 'ILMU_API_KEY' $key; Set-Setting 'RUNPOD_API_KEY' $key; Invoke-Apply }  # AI through LARIS Cloud signs in with the licence key
    else { [void](DcOk restart app) }  # LARIS remembers the licence for a minute
    Ok $last
}
function Invoke-Status {
    Add-DockerPath
    if ($Json) {
        $in = Test-Installed
        $daemon = [bool](DockerText info --format '{{.OSType}}')
        [pscustomobject]@{
            version = Get-LarisVersion; installed = $in; finished = (Test-Path $DoneFile); docker = $daemon; url = $(if ($in) { Get-PublicUrl } else { '' })
            services = @(if ($in -and $daemon) { Get-Running }); ready = ($in -and (Test-Url "$Local/ready")); path = (Test-OnPath); anywhere = "$(Get-Setting 'ANYWHERE')"
            site = $(if (Get-Setting 'SITE_DIR') { "$(Join-Path $Root 'site')" } else { '' }); php = "$(Get-Setting 'SITE_PHP')"; whose = $(if ($in -and $daemon) { Get-Whose })
            running = ($in -and $daemon -and @(Get-Running).Count -gt 0); update = ''; previous = $(if (Test-Path "$Prev/version") { (Get-Content "$Prev/version" -TotalCount 1) } else { '' })
        } | ConvertTo-Json -Compress
        return
    }
    Assert-Installed
    Say "LARIS Enterprise $(Get-LarisVersion)  at  $(Get-PublicUrl)"
    Dc ps --format 'table {{.Service}}\t{{.Status}}'
    $w = Get-Whose
    if ($w) { Say "It belongs to $($w.text)" }
    if (Test-Url "$Local/ready") { Ok 'The app answers and the database is reachable.' } else { Warn "The app does not answer on /ready: $Tool doctor" }
}
function Test-DockerAutoStart {
    $f = Join-Path $env:APPDATA 'Docker\settings-store.json'
    try { [bool]((Get-Content $f -Raw | ConvertFrom-Json).AutoStart) } catch { $false }
}
function Get-Mended {  # how often Docker started a part again, and the last reason scripts/healthy.py wrote down
    $n = 0; foreach ($i in @(Dc ps -aq db app backup)) { $n += [int](DockerText inspect -f '{{.RestartCount}}' $i) }
    if ($n) { $id = @(Dc ps -q app)[0]; $last = if ($id) { (DockerText exec $id cat /tmp/laris-restarts) -split "`n" | Select-Object -Last 1 }; "LARIS mended itself: $n restart$(if ($n -ne 1) { 's' }) since the last update.$(if ($last) { " The last one written down: $last" })" }
}
function Invoke-Startup {
    Assert-Installed
    if (-not $OnWindows -or (Test-DockerAutoStart)) { Say 'LARIS starts when Docker does. What ends or hangs is started again.' }
    else { Say 'LARIS starts when Docker Desktop does, and Docker Desktop does not start by itself: turn on "Start Docker Desktop when you sign in" (Docker Desktop, Settings, General).' }
    if ($m = Get-Mended) { Say $m }
}
function Invoke-Overview {
    Assert-Installed
    $rows = @()
    if (Test-Url "$Local/ready") { try { $rows += @((Box app python scripts/overview.py --json) -join '' | ConvertFrom-Json | ForEach-Object { $_ }) } catch { $rows += [pscustomobject]@{ level = 'warn'; name = 'Licence'; text = 'Could not be read. The health check says why.'; go = 'Health' } } }
    $rows += [pscustomobject]@{ level = 'ok'; name = 'Version'; text = "$(Get-LarisVersion)."; go = '' }
    $free = [math]::Round((Get-PSDrive -Name (Split-Path -Qualifier $Root).TrimEnd(':')).Free / 1GB)
    $rows += [pscustomobject]@{ level = $(if ($free -lt 5) { 'warn' } else { 'ok' }); name = 'Disk'; text = "$free GB free on this disk."; go = 'Usage' }
    if ($OnWindows) { $rows += [pscustomobject]@{ level = $(if (Test-DockerAutoStart) { 'ok' } else { 'warn' }); name = 'Starts'; text = $(if (Test-DockerAutoStart) { 'By itself when you sign in to Windows, with Docker Desktop.' } else { 'Not by itself: turn on "Start Docker Desktop when you sign in" in Docker Desktop, Settings, General.' }); go = '' } }
    if ($m = Get-Mended) { $rows += [pscustomobject]@{ level = 'warn'; name = 'Restarts'; text = $m; go = 'Console' } }
    if ($Json) { ConvertTo-Json -Compress -Depth 4 -InputObject @{ rows = $rows; log = @() } } else { $rows | ForEach-Object { '  {0,-14} {1}' -f $_.name, $_.text } }
}
function Invoke-Usage {  # what takes the space, and how every backup place is doing (scripts/usage.py)
    Assert-Installed
    $image = 0; foreach ($i in @(Dc images -q | Select-Object -Unique)) { $image += [long](DockerText image inspect --format '{{.Size}}' $i) }
    $dumps = [long](Get-ChildItem (Join-Path $Root 'backups') -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    $d = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Root))
    $a = @('python', 'scripts/usage.py', '--part', "program=$image", '--part', "backups=$dumps", '--free', "$($d.AvailableFreeSpace)", '--total', "$($d.TotalSize)"); if ($Json) { $a += '--json' }
    if (-not (BoxOk app @a)) { Die 'What LARIS uses could not be measured. The health check says why.' }
}
function Invoke-Doctor {
    Assert-Installed
    $script:bad = $false
    function Line([string]$level, [string]$text, [string]$fix = '') {
        $c = @{ PASS = 'Green'; WARN = 'Yellow'; FAIL = 'Red' }[$level]
        Write-Host "[$level] $text" -ForegroundColor $c
        if ($fix) { Say "       fix: $fix" }
        if ($level -eq 'FAIL') { $script:bad = $true }
    }
    Say 'This computer'
    foreach ($c in @(Get-HostChecks)) { Line $c.level "$($c.name): $($c.message)" $c.fix }
    $running = Get-Running
    foreach ($s in 'db', 'app', 'backup') {
        if ($running -contains $s) { Line PASS "service ${s}: running" } else { Line FAIL "service ${s}: not running" "$Tool start, then $Tool logs $s" }
    }
    if ($OnWindows -and -not (Test-DockerAutoStart)) {
        Line WARN 'after a restart: Docker Desktop does not start by itself, so LARIS stays off until someone starts it.' 'Docker Desktop, Settings, General: turn on "Start Docker Desktop when you sign in".'
    }
    $d = Get-Setting 'DOMAIN'
    if ($d) {
        if (Test-Url "https://$d/ready" 10) { Line PASS "web address: https://$d answers with a valid certificate" }
        else { Line WARN "web address: https://$d did not answer from this computer" "Check that the address points here and that ports 80 and 443 are open, then $Tool logs caddy" }
    }
    $made = DockerText image inspect laris-app:current --format '{{.Created}}'
    if ($made) {
        $days = [int]((Get-Date) - [DateTime]::Parse($made.Substring(0, 10), [Globalization.CultureInfo]::InvariantCulture)).TotalDays
        if ($days -gt 90) { Line WARN "security: the app image is $days days old" "$Tool security" } else { Line PASS "security: the app image is $days days old" }
    }
    Say ''
    Say 'Inside LARIS'
    $ErrorActionPreference = 'Continue'
    if ($Bundle) {
        $out = Join-Path $Root "laris-diagnostics-$(Get-Date -Format yyyyMMdd-HHmmss)"
        if (-not (BoxOk app python scripts/doctor.py --bundle /tmp/laris-diagnostics.zip)) { $script:bad = $true }
        if (-not (DcQuiet cp app:/tmp/laris-diagnostics.zip "$out.zip")) { Warn 'could not copy the bundle out of the container' }
        # recent log lines with addresses, emails and long tokens removed
        $log = & docker compose logs --no-color --tail 300 app 2>&1 | ForEach-Object {
            "$_" -replace '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]+', '<email>' -replace '[A-Za-z0-9_-]{32,}', '<token>' -replace '[0-9]{1,3}(\.[0-9]{1,3}){3}', '<ip>'
        }
        [IO.File]::WriteAllText("$out-log.txt", ($log -join "`n"), $Utf8)
        Ok "Send these two files at https://larisniaga.com/#/report?app=enterprise : $out.zip and $out-log.txt (no passwords, keys or customer data are in them)."
    } else {
        Box app python scripts/doctor.py | ForEach-Object { Write-Host ($_ -creplace 'laris\.sh', $Tool) }
        if ($LASTEXITCODE) { $script:bad = $true }
    }
    if ($script:bad) { $script:Exit = 1 }
}
function Invoke-Logs { Assert-Installed; $svc = if ($A1 -eq 'all') { @() } elseif ($A1) { @($A1) } else { @('app') }; if ($NoFollow) { Dc logs --no-color --tail 200 @svc } else { Dc logs --tail 200 -f @svc } }
function Start-Laris { Assert-Installed; Assert-Host; Step 'Starting LARIS'; if (-not (DcOk up -d)) { Die 'LARIS could not be started: the lines above say why.' }; Show-Ready 'LARIS is running.' 420 }
function Stop-Laris { Assert-Installed; Step 'Stopping LARIS'; if (-not (DcOk stop)) { Die 'LARIS could not be stopped: the lines above say why.' }; Ok "Stopped. Your data is kept. Start again with: $Tool start" }
function Restart-Laris { Assert-Installed; Step 'Restarting LARIS'; if (-not (DcOk up -d --force-recreate app)) { Die 'The restart failed: the lines above say why.' }; Show-Ready 'LARIS is running.' }

# ---------------------------------------------------------------- change
function Invoke-Apply { if (-not (DcOk up -d)) { Die 'Saved, but LARIS could not be restarted with it: the lines above say why.' }; Show-Ready 'Applied.' }
function Invoke-Config {
    Assert-Installed
    switch ($(if ($A1) { $A1 } else { 'list' })) {
        'list' { foreach ($l in @(Read-EnvLines)) { if ($l -cmatch '^([A-Z][A-Z0-9_]*)=(.*)$') { $n = $Matches[1]; $v = $Matches[2] -replace "^'|'$", ''; "$n = $(if ($n -match $SecretName) { '(set, hidden)' } else { $v })" } } }
        'get' { if (-not $A2) { Die 'usage: config get NAME' }; $v = Get-Setting $A2; if ($A2 -match $SecretName) { '*' * $v.Length } else { $v } }
        'set' {
            $value = if ($A3) { $A3 } else { $env:LARIS_VALUE }
            if (-not $A2 -or -not $value) { Die 'usage: config set NAME value' }
            Set-Setting $A2 $value; Ok "$A2 saved."; Invoke-Apply
        }
        'unset' { if (-not $A2) { Die 'usage: config unset NAME' }; Remove-Setting $A2; Ok "$A2 removed."; Invoke-Apply }
        default { Die 'usage: config list | get NAME | set NAME value | unset NAME' }
    }
}
function Invoke-Domain {
    Assert-Installed
    if (-not $A1) { Die 'usage: domain your.address.example   (or: domain none, to serve on this computer only)' }
    if (Get-Setting 'ANYWHERE') { Die "People reach this server at $(Get-PublicUrl) now. Turn that off first: $Tool anywhere off" }
    Step 'Changing the web address'
    if ($A1 -eq 'none') { Set-Address ''; [void](DcQuiet --profile tls stop caddy) } else { Assert-Domain $A1; Set-Address $A1 }
    Invoke-Apply
    Ok "Now served at $(Get-PublicUrl)."
    if ($A1 -ne 'none') { Say 'HTTPS needs the address to point at this computer and ports 80 and 443 to be open (router and Windows Firewall).' }
}
function Invoke-Anywhere {  # an address of ours that leads here through a tunnel this computer opens itself
    Assert-Installed
    if (-not $A1) { Die 'usage: anywhere NAME   (people then open https://NAME.<our address>), or: anywhere off' }
    if ($A1 -eq 'off') {
        if (Get-Setting 'ANYWHERE') {
            [void](DcQuiet --profile anywhere rm -sf anywhere)  # first: a tunnel that is in use cannot be removed
            Remove-Setting 'ANYWHERE'; Remove-Setting 'TUNNEL_TOKEN'; Set-Address ''
            Invoke-Apply
        }
        $got = @(Box app python scripts/anywhere.py back)
        if ($got[-1] -ne 'ok') { Die "Nobody can come in from outside any more, but the address is still kept for you. To give it back, do this again later. ($("$($got[-1])" -replace '^ERROR: ', ''))" }
        Ok "Off. LARIS is at $Local again, on this computer only."
        return
    }
    if (Get-Setting 'DOMAIN') { Die "This server has its own address already, $(Get-PublicUrl). To use one of ours instead, first: $Tool domain none" }
    if ($A1 -notmatch '^[A-Za-z0-9-]+$') { Die 'Use 3 to 40 small letters, digits and dashes for the address.' }
    $got = @(Box app python scripts/anywhere.py take $A1 | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    if ($got.Count -lt 2 -or $got[-1] -like 'ERROR: *') { Die ("$(if ($got) { $got[-1] } else { 'nothing came back' })" -replace '^ERROR: ', '') }
    Assert-Domain $got[-2]; Set-Address ''
    Set-Setting 'ANYWHERE' $got[-2]; Set-Setting 'TUNNEL_TOKEN' $got[-1]; Set-Setting 'COMPOSE_PROFILES' 'anywhere'; Set-Setting 'APP_PUBLIC_URL' "https://$($got[-2])"
    Invoke-Apply
    Step "Trying https://$($got[-2])"
    foreach ($i in 1..20) {
        if (Test-Url "https://$($got[-2])/ready") { Ok "People can now open LARIS from anywhere at https://$($got[-2]). It works while this computer is on and online."; return }
        Start-Sleep 3
    }
    Warn "The address is yours: https://$($got[-2]). It does not answer yet; a new address can need a few minutes. If it stays like this: $Tool logs anywhere"
}
function Invoke-Site {  # the business's own home page, served at /site/ (src/homepage.py)
    Assert-Installed
    $dir = Join-Path $Root 'site'
    switch ("$A1 $A2".Trim()) {
        'on' {
            [void](New-Item -ItemType Directory -Force $dir)
            if (-not (Get-ChildItem $dir -Force)) {
                Copy-Item (Join-Path $Root 'enterprise/site/*') $dir
                $info = @(Box app python scripts/site.py) -join "`n"
                if ($info -like '*</info>*') { [IO.File]::WriteAllText((Join-Path $dir 'info.xml'), "$info`n", $Utf8) }
            }
            if (-not (@('index.html', 'index.htm', 'index.php') | Where-Object { Test-Path (Join-Path $dir $_) })) { Die "There is no index.html or index.php in $dir, so there is no page to show." }
            Set-Setting 'SITE_FOLDER' './site'; Set-Setting 'SITE_DIR' '/site'; Invoke-Apply
            Ok "$(Get-PublicUrl) now opens with your own home page. Its files are in $($dir): a change shows as soon as you save it. Everything in that folder can be opened by anyone."
        }
        'off' { Remove-Setting 'SITE_DIR'; Remove-Setting 'SITE_FOLDER'; Invoke-Apply; Ok "LARIS opens with its sign-in page again. Your files are still in $dir." }
        'php on' {
            Step 'Building LARIS with PHP. This takes a few minutes'
            Set-Setting 'SITE_PHP' 'php-cgi'
            if (-not (DcOk build app)) { Remove-Setting 'SITE_PHP'; Die 'LARIS could not be built with PHP, so nothing was changed. Check the internet connection.' }
            Invoke-Apply; Ok 'Pages that end in .php now run.'
        }
        'php off' { Remove-Setting 'SITE_PHP'; Invoke-Apply; Ok 'Pages that end in .php are not shown any more.' }
        '' { if (Get-Setting 'SITE_DIR') { Say "On: $dir, at $(Get-PublicUrl)/site/, $(if (Get-Setting 'SITE_PHP') { 'with' } else { 'without' }) PHP" } else { Say 'Off: LARIS opens with its sign-in page.' } }
        default { Die 'usage: site on | site off | site php on | site php off' }
    }
}
function Read-Hidden([string]$q) { (New-Object Net.NetworkCredential '', (Read-Host $q -AsSecureString)).Password }
function Invoke-Chats {  # the business's own Telegram bot and WhatsApp Business account: scripts/chats.py, inside the app container
    Assert-Installed
    $a = @($A1, $A2 | Where-Object { $_ })
    if ($A1 -and -not $A2 -and -not [Console]::IsInputRedirected) {
        if ($A1 -eq 'whatsapp' -and -not $Number) { $script:Number = Read-Host 'The phone number ID (digits), from the WhatsApp page of your app at Meta' }
        if (-not $env:LARIS_VALUE) {
            $env:LARIS_VALUE = Read-Hidden $(if ($A1 -eq 'telegram') { 'The token @BotFather gave you' } else { 'The access token of your app at Meta' })
            if ($A1 -eq 'whatsapp') { $env:LARIS_VALUE2 = Read-Hidden 'The app secret, from App settings, Basic' }
        }
    }
    if ($Bot) { $a += '--bot', $Bot }; if ($Number) { $a += '--number', $Number }; if ($Business) { $a += '--business', $Business }; if ($Json) { $a += '--json' }
    if ("$a" -match '"' -or @($a | Where-Object { $_ -match '\s.*\\$' })) { Die 'Leave out double quotes, and a backslash at the end.' }
    $id = Get-Box app
    & { $ErrorActionPreference = 'Continue'; & docker exec -e LARIS_VALUE -e LARIS_VALUE2 $id python scripts/chats.py @a }
    $good = $LASTEXITCODE -eq 0
    $env:LARIS_VALUE = $null; $env:LARIS_VALUE2 = $null
    if (-not $good) { $script:Exit = 1 }
}
function Invoke-Devices {  # which devices may sign in, when only approved ones may: scripts/devices.py, inside the app container
    Assert-Installed
    $a = @($A1, $A2 | Where-Object { $_ }); if ($Business) { $a += '--business', $Business }
    if ("$a" -match '"' -or @($a | Where-Object { $_ -match '\s.*\\$' })) { Die 'Leave out double quotes, and a backslash at the end.' }
    $id = Get-Box app
    & { $ErrorActionPreference = 'Continue'; & docker exec $id python scripts/devices.py @a }
    if ($LASTEXITCODE -ne 0) { $script:Exit = 1 }
}
function Invoke-Limits {  # what LARIS may use of this computer, and whom it tells: scripts/limits.py, inside the app container. Docker keeps the limits, so what changed is started again
    Assert-Installed
    $a = @($A1, $A2, $A3 | Where-Object { $_ })
    foreach ($k in 'Cores', 'Memory', 'Disk', 'Number', 'To', 'Business') { $v = Get-Variable $k -ValueOnly; if ($v) { $a += "--$($k.ToLower())", $v } }
    if ($At) { $a += '--at', "$At" }; if ($Json) { $a += '--json' }
    if ($A1 -eq 'tell' -and $A2 -eq 'hook' -and -not $A3 -and -not $env:LARIS_VALUE -and -not [Console]::IsInputRedirected) { $env:LARIS_VALUE = Read-Hidden 'The address of the channel (an incoming webhook)' }
    if ("$a" -match '"' -or @($a | Where-Object { $_ -match '\s.*\\$' })) { Die 'Leave out double quotes, and a backslash at the end.' }
    $id = Get-Box app
    $got = @(& { $ErrorActionPreference = 'Continue'; & docker exec -e LARIS_VALUE $id python scripts/limits.py @a })
    $good = $LASTEXITCODE -eq 0
    $env:LARIS_VALUE = $null
    $got | Where-Object { $_ -cnotlike 'SET *' }
    if (-not $good) { $script:Exit = 1; return }
    $new = @($got | Where-Object { $_ -clike 'SET *' })
    foreach ($x in $new) { $n, $v = $x.Substring(4).Trim() -split '=', 2; if ($v) { Set-Setting $n $v } else { Remove-Setting $n } }
    if ($new) { Invoke-Apply }
}
function Invoke-Ai {  # which AI services LARIS asks, for what, in which order: scripts/ai.py, inside the app container
    Assert-Installed
    if ($A1 -eq 'own' -and $A2) { $env:LARIS_VALUE = $A2; $script:A2 = ''; $a = @('own') } else { $a = @($A1, $A2 | Where-Object { $_ }) }
    foreach ($k in 'Url', 'Text', 'Photo', 'Voice', 'Limit', 'Warn', 'Name', 'Move') { $v = Get-Variable $k -ValueOnly; if ($v) { $a += "--$($k.ToLower())", $v } }
    if ($On) { $a += '--on' }; if ($Off) { $a += '--off' }; if ($Anyway) { $a += '--anyway' }; if ($Json) { $a = @('--json') + $a }
    if (-not $env:LARIS_VALUE -and ($AskKey -or $A1 -in 'add', 'own') -and -not [Console]::IsInputRedirected) {
        $env:LARIS_VALUE = Read-Hidden 'The key of this AI service (empty when it needs none)'
    }
    if ("$a" -match '"' -or @($a | Where-Object { $_ -match '\s.*\\$' })) { Die 'Leave out double quotes, and a backslash at the end.' }
    $env:AI_SERVICES_KEYS = Get-Setting 'AI_SERVICES_KEYS'
    $id = Get-Box app
    $got = @(& { $ErrorActionPreference = 'Continue'; & docker exec -e AI_SERVICES_KEYS -e LARIS_VALUE $id python scripts/ai.py @a })
    $good = $LASTEXITCODE -eq 0
    $env:AI_SERVICES_KEYS = $null; $env:LARIS_VALUE = $null
    $new = @($got | Where-Object { $_ -clike 'SAVE=*' })
    $got | Where-Object { $_ -cnotlike 'SAVE=*' }
    if (-not $good) { $script:Exit = 1; return }
    if ($new) { Set-Setting 'AI_SERVICES_KEYS' $new[-1].Substring(5).Trim(); Invoke-Apply }
}
function Invoke-Offsite {
    Assert-Installed
    $ep = $env:OFFSITE_ENDPOINT; $bucket = $env:OFFSITE_BUCKET; $ak = $env:OFFSITE_KEY_ID; $sk = $env:OFFSITE_SECRET
    if (-not $ep) {
        Say 'Encrypted backups to an S3-compatible bucket you own (Cloudflare R2, Backblaze B2, AWS S3, MinIO). Make the bucket private first.'
        $ep = Ask 'Endpoint (for example https://<account>.r2.cloudflarestorage.com)'; $bucket = Ask 'Bucket name'; $ak = Ask 'Access key id'
        if (-not $sk -and -not [Console]::IsInputRedirected) { $sk = (New-Object Net.NetworkCredential '', (Read-Host 'Secret access key' -AsSecureString)).Password }
    }
    if (-not ($ep -and $bucket -and $ak -and $sk)) { Die 'The endpoint, bucket name, access key id and secret access key are all needed.' }
    if ("$ep$bucket$ak$sk" -match '[\s'']') { Die 'These values cannot contain spaces, line breaks or single quotes.' }
    $env:OFFSITE_ENDPOINT = $ep; $env:OFFSITE_BUCKET = $bucket; $env:OFFSITE_KEY_ID = $ak; $env:OFFSITE_SECRET = $sk
    $script:A3 = if ($Command -eq 'places') { $A3 } else { $A1 }; $script:A1 = 'add'; $script:A2 = 's3'
    Invoke-Places
}
$PlacesFile = Join-Path $Root 'backup-config/places.json'
function Clear-Folders { foreach ($n in 1, 2, 3) { if (-not ((Test-Path $PlacesFile) -and (Select-String -LiteralPath $PlacesFile -Pattern "`"/folder$n`"" -SimpleMatch -Quiet))) { Remove-Setting "BACKUP_FOLDER$n" } } }
function Invoke-Places {  # where copies go, when, with what in them, in which order: enterprise/backups.py, inside the backup container
    Assert-Installed
    $a = @($A1, $A2, $A3 | Where-Object { $_ }); $had = Test-Path $PlacesFile; $names = @()
    foreach ($k in 'At', 'Days', 'What', 'Keep', 'Name', 'Move') { $v = (Get-Variable $k -ValueOnly) -join ','; if ($v) { $a += "--$($k.ToLower())", $v } }
    if ($On) { $a += '--on' }; if ($Off) { $a += '--off' }; if ($Json) { $a += '--json' }
    if ($A1) {
        New-Item -ItemType Directory -Force (Join-Path $Root 'backup-config') | Out-Null
        Protect-Path (Join-Path $Root 'backup-config')
        Set-Setting 'LARIS_FOLDER' '.'; Set-Setting 'BACKUP_CONFIG_MODE' 'rw'
        if ("$A1 $A2" -eq 'add folder') {
            if (-not ($Path -and (Test-Path -LiteralPath $Path -PathType Container))) { Die 'Give the folder with -Path; it has to exist already, best on another disk.' }
            $env:LARIS_PLACE_SHOWN = (Resolve-Path -LiteralPath $Path).ProviderPath; Clear-Folders
            $n = 1, 2, 3 | Where-Object { (Get-Setting "BACKUP_FOLDER$_") -in '', $null, $env:LARIS_PLACE_SHOWN } | Select-Object -First 1
            if (-not $n) { Die 'Copies already go to three folders. Remove one first.' }
            Set-Setting "BACKUP_FOLDER$n" $env:LARIS_PLACE_SHOWN; $a += '--path', "/folder$n"; $names = @('LARIS_PLACE_SHOWN')
        } elseif ("$A1 $A2" -eq 'add s3') {
            if (-not $env:OFFSITE_SECRET) { Invoke-Offsite; return }
            $names = 'OFFSITE_ENDPOINT', 'OFFSITE_BUCKET', 'OFFSITE_KEY_ID', 'OFFSITE_SECRET'
        }
        if (-not (DcQuiet up -d backup)) { Die "The backup service could not be started: $Tool logs backup" }
    }
    $id = Get-Box backup; $e = @($names | ForEach-Object { '-e'; $_ })
    & { $ErrorActionPreference = 'Continue'; & docker exec @e $id python3 /backups.py @a | Out-Host }
    $good = $LASTEXITCODE -eq 0
    if ($A1 -eq 'remove') { Clear-Folders }
    if (-not $had -and (Test-Path $PlacesFile)) { [void](DcQuiet up -d --force-recreate backup) }  # from now on it follows the list
    if (-not $good) { $script:Exit = 1 }
}
function Reset-Owner {
    Assert-Installed
    if ($List -or -not ($A1 -or $env:LARIS_USER)) { Box app python scripts/create_token.py list; if ($List) { return } }
    $who = if ($A1) { $A1 } elseif ($env:LARIS_USER) { $env:LARIS_USER } else { Ask 'User (name as listed)' }
    $name = if ($A2) { $A2 } elseif ($env:LARIS_SIGNIN) { $env:LARIS_SIGNIN } else { Ask 'New sign-in name' 'owner' }
    if (-not $who) { Die 'A user is needed.' }
    if ("$who$name" -match '"' -or "$who`n$name" -match '(?m)\\$') { Die 'Names cannot contain a double quote or end with a backslash.' }
    if ($env:LARIS_NEW_PASSWORD) { $done = BoxOk app -e LARIS_NEW_PASSWORD python scripts/create_token.py account $who $name --reactivate }
    else { & docker compose exec app python scripts/create_token.py account $who $name --reactivate; $done = $LASTEXITCODE -eq 0 }
    if (-not $done) { Die 'The password was not changed: see the message above.' }
}

# ---------------------------------------------------------------- backup and restore
function Get-Dumps { @(Get-ChildItem (Join-Path $Root 'backups') -Filter 'laris-*.sql.gz' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending) }
function New-Dump {  # a backup right now; returns its path
    $good = if (Test-Path $PlacesFile) { BoxQuiet backup python3 /backups.py local } else { BoxQuiet backup bash /backup.sh /backups }
    if (-not $good) { Die "The backup failed, so nothing was changed. Look at: $Tool logs backup" }
    $f = Get-Dumps | Where-Object { $_.Name -match '^laris-\d{8}-\d{6}\.sql\.gz$' } | Select-Object -First 1
    if (-not $f) { Die 'The backup ran but no dump file was found in the backups folder.' }
    $f.FullName
}
function Save-Database([string]$to) {  # packed inside the container: Windows PowerShell damages binary data in a pipe
    if (-not (BoxQuiet db sh -c 'set -o pipefail; pg_dump -U laris --no-owner --no-privileges laris | gzip > /tmp/laris-out.sql.gz')) { return $false }
    $good = DcQuiet cp db:/tmp/laris-out.sql.gz $to
    [void](BoxQuiet db rm -f /tmp/laris-out.sql.gz)
    $good -and (Test-Path $to) -and (Get-Item $to).Length -gt 0
}
function Restore-Dump([string]$dump) {
    if (-not (DcQuiet cp $dump db:/tmp/laris-in.sql.gz)) { Die "could not read $dump, or the database is not running ($Tool start)" }
    if (-not (BoxQuiet db gzip -t /tmp/laris-in.sql.gz)) { Die "$dump is not a complete backup file; it will not be used" }
    $safety = Join-Path $Root "backups/laris-before-restore-$(Get-Date -Format yyyyMMdd-HHmmss).sql.gz"
    if (-not (Save-Database $safety)) { Die 'The current data could not be saved first, so nothing was changed.' }
    Ok "The data as it is now was saved to $safety"
    if (-not (DcQuiet stop app backup)) { Die 'LARIS could not be paused for the restore, so nothing was changed.' }
    $good = (BoxOk db dropdb -U laris laris) -and (BoxOk db createdb -U laris laris) -and
        (BoxOk db sh -c 'set -o pipefail; gunzip -c /tmp/laris-in.sql.gz | psql -U laris -d laris -v ON_ERROR_STOP=1 -1 -q')
    [void](BoxQuiet db rm -f /tmp/laris-in.sql.gz)
    if (-not $good) { Die "The restore FAILED and the database is empty or partial. Put the earlier data back with: $Tool restore `"$safety`"" }
    if (-not (DcOk up -d)) { Die 'The data is back, but LARIS could not be started: the lines above say why.' }
    Ok "Restored from $dump"
}
function Invoke-Backup {
    Assert-Installed
    if (Test-Path $PlacesFile) { $script:A1 = 'run'; Invoke-Places; return }
    Step 'Backing up'; Ok "Backup done: $(New-Dump)"
}
function Invoke-Restore {
    Assert-Installed
    if ($List -or -not $A1) { foreach ($f in Get-Dumps) { '{0:yyyy-MM-dd HH:mm}  {1,8:N1} MB  {2}' -f $f.LastWriteTime, ($f.Length / 1MB), $f.FullName }; if (-not $List) { Die 'usage: restore <file from the list>' }; return }
    if (-not (Test-Path $A1)) { Die "no such file: $A1" }
    $file = (Resolve-Path $A1).Path
    Assert-Typed 'restore' "This replaces ALL current data with $file. The current data is saved first."
    Step 'Putting the backup back'
    Restore-Dump $file
    Show-Ready 'LARIS is running.'
}

# ---------------------------------------------------------------- update, security, rollback
function Sync-Dir([string]$from, [string]$to) {  # make $to the same as $from, in place: renaming a folder fails on Windows while a container has a file in it open
    New-Item -ItemType Directory -Force $to | Out-Null
    foreach ($x in @(Get-ChildItem -LiteralPath $to -Force)) { if (-not (Test-Path -LiteralPath (Join-Path $from $x.Name))) { Remove-Item -LiteralPath $x.FullName -Recurse -Force } }
    foreach ($x in @(Get-ChildItem -LiteralPath $from -Force)) {
        $t = Join-Path $to $x.Name
        if ($x.PSIsContainer) { Sync-Dir $x.FullName $t } else { Copy-Item -LiteralPath $x.FullName -Destination $t -Force }
    }
}
function Set-Code([string]$from) {
    $key = Join-Path $PSScriptRoot 'license_public.key'  # yours, not part of a release
    if ((Test-Path $key) -and -not (Test-Path "$from/enterprise/license_public.key")) { Copy-Item $key "$from/enterprise/" }
    foreach ($d in $CodeDirs) { if (Test-Path "$from/$d") { Sync-Dir "$from/$d" (Join-Path $Root $d) } }
    foreach ($f in $CodeFiles) { if (Test-Path "$from/$f") { Copy-Item "$from/$f" (Join-Path $Root $f) -Force } }
    $reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{7B0E5B1C-3C0E-4B0B-9C7E-5A1B0E2D4F61}_is1'  # what "Installed apps" shows
    if ($OnWindows -and (Test-Path $reg)) { Set-ItemProperty $reg DisplayVersion (Get-LarisVersion) }
}
function Expand-Tar([string]$file, [int]$strip) {
    $tmp = Join-Path ([IO.Path]::GetTempPath()) "laris-$([guid]::NewGuid().ToString('N'))"
    New-Item -ItemType Directory $tmp | Out-Null
    & $Tar -xzf $file -C $tmp "--strip-components=$strip"
    if ($LASTEXITCODE) { Die "could not unpack $file" }
    $tmp
}
function Save-Previous([string]$dump) {
    if (Test-Path $Prev) { Remove-Item $Prev -Recurse -Force }
    New-Item -ItemType Directory $Prev | Out-Null
    $have = @($CodeDirs + $CodeFiles | Where-Object { Test-Path (Join-Path $Root $_) })
    & $Tar -czf (Join-Path $Prev 'source.tar.gz') @have
    if ($LASTEXITCODE) { Die 'could not keep a copy of the current version, so nothing was changed' }
    [IO.File]::WriteAllText("$Prev/version", (Get-LarisVersion)); [IO.File]::WriteAllText("$Prev/dump", $dump)
    [void](DockerQuiet tag laris-app:current laris-app:previous)
}
function Restore-Previous {
    if (-not (Test-Path "$Prev/source.tar.gz")) { Die 'There is no previous version to go back to.' }
    Say "Putting the previous version ($(Get-Content "$Prev/version")) back..."
    $tmp = Expand-Tar "$Prev/source.tar.gz" 0
    Set-Code $tmp
    Remove-Item $tmp -Recurse -Force
    if (DockerQuiet image inspect laris-app:previous) { [void](DockerQuiet tag laris-app:previous laris-app:current); [void](DcOk up -d --no-build) } else { [void](DcOk up -d --build) }
}
function Undo-Update([string]$why) {
    Warn "$why Going back to the version before."
    Restore-Previous
    if (Wait-Ready 240) { Die 'The update was undone. LARIS runs as before and your data was not changed.' }
    Die "The update was undone, but LARIS is not answering yet. Run: $Tool doctor"
}
function Assert-Genuine([string]$file, [string]$sig) {  # checked by the LARIS that runs now, in a throwaway container; the files are copied in, so any folder and drive works
    $ErrorActionPreference = 'Continue'
    $env:LICENSE_PUBLIC_KEY = Get-Setting 'LICENSE_PUBLIC_KEY'
    $id = DockerText create --network none -e LICENSE_PUBLIC_KEY laris-app:current python scripts/release.py verify /tmp/release.tar.gz /tmp/release.sig
    $env:LICENSE_PUBLIC_KEY = $null
    if (-not $id) { Die "The signature could not be checked, so nothing was installed: LARIS has no app image here. Run: $Tool start" }
    $said = ''
    if ((DockerQuiet cp $file "${id}:/tmp/release.tar.gz") -and (DockerQuiet cp $sig "${id}:/tmp/release.sig")) {
        $said = (& docker start -a $id 2>&1 | ForEach-Object { "$_" }) -join "`n"
        $good = $LASTEXITCODE -eq 0
    }
    [void](DockerQuiet rm -f $id)
    if ($said) { Say $said }
    if ($said -match 'REFUSED') { Die 'Not installed: this file is not a genuine LARIS release.' }
    if (-not $good) { Die 'The signature could not be checked, so nothing was installed. The lines above say why.' }
}
function Invoke-Update {
    Assert-Installed
    if (-not $A1 -or -not (Test-Path $A1)) { Die 'usage: update <laris-X.Y.Z.tar.gz> [-Sig <file>]   (the .sig file next to it is found by itself)' }
    $file = (Resolve-Path $A1).Path
    $s = if ($Sig) { $Sig } else { "$file.sig" }
    if (-not (Test-Path $s)) { Die "The signature file $s is missing. A release without its signature is never installed." }
    $s = (Resolve-Path $s).Path
    Step '1/4 Checking the signature'
    Assert-Host
    Assert-Genuine $file $s
    $tmp = Expand-Tar $file 1
    try {
        $old = Get-LarisVersion
        $new = if (Test-Path "$tmp/VERSION") { (Get-Content "$tmp/VERSION" -TotalCount 1).Trim() } else { '' }
        if ($new -notmatch '^\d+(\.\d+){1,2}(\.(ALPHA|BETA|RC))?$') { Die 'The release has no readable version.' }
        if (-not (Test-Path "$tmp/enterprise/laris.ps1")) { Die 'This release has no Windows tool in it, so it cannot be installed from here.' }
        if (-not $Force -and (Get-Rank $new) -le (Get-Rank $old)) { Die "This is version $new and you run ${old}: not newer. Use -Force to install it anyway." }
        Step "2/4 Backing up and keeping version $old"
        $dump = New-Dump
        Ok "Backed up to $dump"
        Save-Previous $dump
        Step "3/4 Building version $new"
        $good = $false
        try { Set-Code $tmp; $good = DcOk build --pull app backup db } catch { Warn "$_" }
        if (-not $good) { Undo-Update 'The new version could not be built.' }
        Step "4/4 Starting version $new"
        if (-not ((DcOk up -d) -and (Wait-Ready 420))) { Undo-Update 'The new version did not start.' }
        Ok "LARIS is now $new."
        Say "If something looks wrong: $Tool rollback"
    } finally { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
function Invoke-Security {
    Assert-Installed
    Step '1/3 Backing up'
    Assert-Host
    $dump = New-Dump
    Ok "Backed up to $dump"
    Save-Previous $dump
    Step '2/3 Rebuilding on fresh base images'
    if (-not (DcOk --profile tls pull caddy)) { Die 'The fresh images could not be downloaded, so nothing was changed. Check the internet connection.' }
    if (-not (DcOk build --pull --no-cache app backup db)) { Undo-Update 'The refreshed images could not be built.' }
    Step '3/3 Starting'
    if (-not ((DcOk up -d) -and (Wait-Ready 420))) { Undo-Update 'The refreshed images did not start.' }
    Ok "Updated. LARIS is the same version ($(Get-LarisVersion)); the system layers underneath are current."
    Say 'Windows Update and Docker Desktop updates are yours to apply as usual.'
}
$Bin = Join-Path $Root 'bin'  # its own folder on the PATH, with nothing else in it
$EnvKey = 'Environment'
$PathText = 'With it you can type laris status (or any other command) in every new command window. Without it you would have to give the whole folder each time. It changes nothing else, only this Windows account sees it, and laris path off takes it away.'
function Get-UserPath { $k = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($EnvKey); try { [string]$k.GetValue('Path', '', 'DoNotExpandEnvironmentNames') } finally { $k.Close() } }
function Test-OnPath { $OnWindows -and @((Get-UserPath) -split ';' | ForEach-Object { $_.Trim().TrimEnd('\') }) -contains $Bin }
function Set-OnPath([bool]$on) {
    if ($on) { New-Item -ItemType Directory -Force $Bin | Out-Null; [IO.File]::WriteAllText("$Bin\laris.cmd", "@powershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0..\enterprise\laris.ps1`" %*`r`n") }
    if ($on -ne (Test-OnPath)) {
        $new = @((Get-UserPath) -split ';' | Where-Object { $_ -and $_.Trim().TrimEnd('\') -ne $Bin }) + @(if ($on) { $Bin })
        $k = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($EnvKey)
        try { $kind = if ($k.GetValueNames() -contains 'Path') { $k.GetValueKind('Path') } else { 'ExpandString' }; $k.SetValue('Path', ($new -join ';'), $kind) } finally { $k.Close() }
        [Environment]::SetEnvironmentVariable('LARIS_NOTHING', $null, 'User')  # tells Windows that the environment changed: new windows see it without signing in again
    }
    if (-not $on -and (Test-Path $Bin)) { Remove-Item $Bin -Recurse -Force }
}
function Invoke-Path {
    if ($A1 -eq 'on') { Set-OnPath $true; Ok 'Done. Open a new command window and type: laris status' }
    elseif ($A1 -eq 'off') { Set-OnPath $false; Ok 'The laris command is taken off your PATH. LARIS itself runs on.' }
    elseif ($A1) { Die 'usage: path on | path off' }
    else { Say "The laris command is $(if (Test-OnPath) { 'on' } else { 'not on' }) your PATH."; Say $PathText }
}
function Invoke-Repair {  # everything that can be made again is made again; the data is in its own volume and folders
    Assert-Installed
    Step '1/3 Building LARIS again from scratch'
    Assert-Host
    if (-not (DcOk build --no-cache app backup)) { Die 'LARIS could not be built, so nothing was changed. Check the internet connection.' }
    Step '2/3 New containers, a backup and fresh database indexes'
    if (-not ((DcOk up -d --force-recreate) -and (Wait-Ready 420))) { Die "LARIS does not answer after the repair. Look at: $Tool logs app" }
    Ok "Backed up to $(New-Dump)"
    if (-not (BoxQuiet db psql -U laris -d laris -c 'reindex database laris')) { Die "The database could not be refreshed. Look at: $Tool logs db" }
    Step '3/3 Checking'
    Show-Ready 'LARIS is repaired and running.'
}
function Invoke-Rollback {
    Assert-Installed
    if (-not (Test-Path "$Prev/source.tar.gz")) { Die 'There is no previous version to roll back to.' }
    Say "This rolls LARIS back from $(Get-LarisVersion) to $(Get-Content "$Prev/version")."
    if (-not (Confirm-Yes 'Roll back?')) { Die 'Cancelled, nothing changed.' }
    $dump = [IO.File]::ReadAllText("$Prev/dump")
    if ($WithData -and -not (Test-Path $dump)) { Die "The backup taken before the update ($dump) is missing, so nothing was changed." }
    Step 'Rolling back to the previous version'
    Restore-Previous
    if ($WithData) { Say 'Putting the data back as it was before the update'; Restore-Dump $dump }
    else { Say "The data was kept as it is now. If the older version cannot read it: $Tool rollback -WithData" }
    Show-Ready "LARIS is running version $(Get-LarisVersion)."
}

# ---------------------------------------------------------------- uninstall
function Invoke-Uninstall {
    Assert-Installed
    if ($KeepData -and $Purge) { Die 'Use -KeepData or -Purge, not both: -Purge deletes this folder with the settings and backups the data needs.' }
    if ($Purge -and (Test-Path (Join-Path $Root '.git'))) { Die 'This folder is a source checkout: -Purge will not delete it.' }
    if ($KeepData) { Say 'Stops LARIS and removes its containers and images. The database, the backups and the settings stay.' }
    else { Say 'Stops LARIS and removes its containers, its images AND its database. A last backup is saved first in your user folder.' }
    if ($Purge) { Say '-Purge also deletes this folder.' }
    Assert-Typed 'uninstall' $(if ($KeepData) { 'LARIS stops working until it is started again.' } else { 'This cannot be undone.' })
    $final = ''
    if (-not $KeepData) {
        Step 'Saving a last backup'
        $final = Join-Path $HOME "laris-final-backup-$(Get-Date -Format yyyyMMdd-HHmmss)"
        New-Item -ItemType Directory $final | Out-Null
        Protect-Path $final
        if (-not (DcQuiet up -d --wait db)) { Die "The database could not be started for the last backup, so nothing was removed. Is Docker running? Look at: $Tool logs db" }
        if (-not (Save-Database "$final/laris.sql.gz")) { Die 'The last backup failed, so nothing was removed.' }
        Copy-Item $EnvFile "$final/env"
        if (Test-Path (Join-Path $Root 'backup-config')) { Copy-Item (Join-Path $Root 'backup-config') $final -Recurse }
        if (Test-Path (Join-Path $Root 'site')) { Copy-Item (Join-Path $Root 'site') $final -Recurse }
        Ok "Last backup (database, settings and backup key): $final  (it holds secrets: keep it private)"
    }
    Step 'Removing LARIS'
    $gone = if ($KeepData) { DcOk --profile tls down --remove-orphans } else { DcOk --profile tls down --remove-orphans -v }
    if (-not $KeepData -and $OnWindows) { Set-OnPath $false }
    if (-not $gone) { Die 'Docker could not remove everything: the lines above say why.' }
    [void](DockerQuiet image rm laris-app:current laris-app:previous laris-backup:local laris-db:local)
    if ($KeepData) { Ok "LARIS is removed and your data is kept. To use it again: $Tool start"; return }
    Remove-Item $EnvFile, $DoneFile -Force -ErrorAction SilentlyContinue  # a later install starts clean; the last backup holds a copy
    if ($Purge) { Set-Location $HOME; Remove-Item $Root -Recurse -Force; Ok 'LARIS and its folder are removed.' }
    else { Ok 'LARIS is removed. This folder and the daily backups in it are left; delete them when you no longer need them.' }
    Say "To bring the data back later: install again, then $Tool restore `"$final/laris.sql.gz`""
}

function Show-Help {
    Say "LARIS Enterprise $(Get-LarisVersion) for Windows   powershell -ExecutionPolicy Bypass -File enterprise\laris.ps1 <command>"
    Say ''
    Say ' Set up'
    Say '   check         look whether this computer is good enough for LARIS; changes nothing'
    Say '   install       set LARIS up: [-Domain D] [-PublicKey K | -PublicKeyFile F] [-Offline] [-Business N -OwnerName N -OwnerUser U -OwnerEmail E] [-AddPath] [-Yes]'
    Say '   path on|off   make laris a command in every command window'
    Say ' Look'
    Say '   status        say whether LARIS is running, which version and at which address'
    Say '   overview      say everything about this server on one page: licence, version, disk, backups'
    Say '   usage         what takes the space on this computer and in the database, and how every backup place is doing'
    Say '   limits        what LARIS may use of this computer: limits -Cores 2 -Memory 4 -Disk 50 -At 80 (GB and percent; 0 takes a limit away).'
    Say '                 limits tell telegram, tell whatsapp -Number N, tell email -To ADDRESS, tell hook (Slack, Discord and others), off after any'
    Say '                 of them stops it; limits test'
    Say '   doctor        check everything, name what is wrong and how to fix it; -Bundle makes two files for support'
    Say '   logs [part]   follow the log of app, db, backup, caddy, anywhere or all; -NoFollow shows the last lines only'
    Say ' Run'
    Say '   start         start LARIS'
    Say '   stop          stop LARIS until you start it again; your data stays'
    Say '   restart       stop and start again'
    Say '   startup       whether LARIS starts by itself, and what was started again'
    Say ' Change'
    Say '   signin        sign in with your LARIS account in the browser: finds your licence key and puts it in'
    Say '   licence KEY   put in another licence key; -Owner NAME also gives that owner the address it was issued to. Without KEY: whose LARIS this is'
    Say '   config        show or change a setting: list, get NAME, set NAME value, unset NAME'
    Say '   domain NAME   set the web address people use, with HTTPS; none serves this computer only'
    Say '   anywhere NAME let people reach this server from anywhere at an address of ours; anywhere off ends it'
    Say '   site on|off   open LARIS with a home page of your own, from the folder site; site php on lets it use PHP'
    Say '   ai            the AI services LARIS asks, in your order; the next one when one fails or its limit is reached.'
    Say '                 ai cloud, ai own KEY (ILMU), ai add NAME -Url ADDRESS -Text MODEL -Photo MODEL -Voice MODEL -Limit CALLS -Warn CALLS,'
    Say '                 ai change NAME (the same, or -Move up, -Off, -On, -AskKey), ai remove NAME, ai test NAME, ai models ADDRESS'
    Say '   reset-owner   give someone a new password when they cannot sign in; -List shows the names'
    Say '   devices       the devices that may sign in, when only approved ones may: devices approve CODE, refuse CODE, remove CODE;'
    Say '                 devices off lets any device in'
    Say ' Data'
    Say '   backup        send a copy to every backup place now, on top of the planned ones'
    Say '   chats         your own Telegram bot and WhatsApp Business account: chats shows them; chats telegram new lets the LARIS bot make one;'
    Say '                 chats telegram, chats whatsapp -Number ID, and off after either one takes it away (-Bot NAME when you have several, up to 10)'
    Say '   places        where copies go, and how it went. places add folder NAME -Path FOLDER, places add s3 NAME, places add cloud (1 GB free),'
    Say '                 places change NAME -At 03:00,15:30 -Days mon,fri -What files,settings,site -Keep 90 -Move up (or -Off, -On, -Name NEW),'
    Say '                 places remove NAME, places run NAME, places test NAME, places get NAME'
    Say '   restore FILE  replace all data with a backup (the data of now is saved first); -List shows them'
    Say '   offsite       add storage you own as a backup place; asks for its address and keys (the same as places add s3)'
    Say ' Versions'
    Say '   update FILE   install a signed laris-<version>.tar.gz; backs up first, undoes itself if it does not start'
    Say '   security      refresh the system parts under LARIS; do it about once a month'
    Say '   rollback      roll back to the version from before the last update; -WithData puts the data back too'
    Say ' Mend or remove'
    Say '   repair        build LARIS again and make its containers new; your data stays'
    Say '   uninstall     remove LARIS and its database, after a last backup; -KeepData keeps the data, -Purge deletes the folder too'
    Say ''
    Say ' The same things with a window: enterprise\LARIS-Enterprise.cmd'
}

# ---------------------------------------------------------------- main
if ($env:LARIS_PS_SOURCE_ONLY -eq '1') { return }
$script:Exit = 0
Set-Location $Root
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = $Utf8 }
Add-DockerPath
try {
    if ((Get-Setting 'LARIS_CLOUD_URL') -eq 'https://laris.larmkx.com') { Set-Setting 'LARIS_CLOUD_URL' 'https://larisniaga.com' }  # set up before we moved: the same service, at its new address
    switch ($Command) {
        'install' { Invoke-Install }
        'check' { $c = @(Get-HostChecks); if ($Json) { ConvertTo-Json -Compress -InputObject $c } else { $c | ForEach-Object { "[$($_.level)] $($_.name): $($_.message) $($_.fix)" } } }
        'status' { Invoke-Status }
        'doctor' { Invoke-Doctor }
        'overview' { Invoke-Overview }
        'usage' { Invoke-Usage }
        'limits' { Invoke-Limits }
        'logs' { Invoke-Logs }
        'start' { Start-Laris }
        'stop' { Stop-Laris }
        'restart' { Restart-Laris }
        'startup' { Invoke-Startup }
        'config' { Invoke-Config }
        'signin' { Invoke-Signin }
        'licence' { Invoke-Licence }
        'domain' { Invoke-Domain }
        'anywhere' { Invoke-Anywhere }
        'site' { Invoke-Site }
        'ai' { Invoke-Ai }
        'chats' { Invoke-Chats }
        'offsite' { Invoke-Offsite }
        'places' { Invoke-Places }
        'reset-owner' { Reset-Owner }
        'devices' { Invoke-Devices }
        'backup' { Invoke-Backup }
        'restore' { Invoke-Restore }
        'update' { Invoke-Update }
        'security' { Invoke-Security }
        'rollback' { Invoke-Rollback }
        'repair' { Invoke-Repair }
        'path' { Invoke-Path }
        'uninstall' { Invoke-Uninstall }
        'version' { Get-LarisVersion }
        'help' { Show-Help }
        default { Write-Host "ERROR: There is no command `"$Command`". $Tool help lists them all." -ForegroundColor Red; $script:Exit = 2 }
    }
} catch {
    $m = "$($_.Exception.Message)"
    if ($m.StartsWith('LARIS: ')) { Write-Host "ERROR: $($m.Substring(7))" -ForegroundColor Red }
    else { Write-Host "ERROR: $m ($($_.InvocationInfo.ScriptName | Split-Path -Leaf):$($_.InvocationInfo.ScriptLineNumber))" -ForegroundColor Red }
    $script:Exit = 1
}
exit $script:Exit
