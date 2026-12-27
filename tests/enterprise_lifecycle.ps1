# The whole life of a LARIS Enterprise install through enterprise/laris.ps1, against a real Docker. Used by .github/workflows/enterprise.yml only:
# it installs into the current folder and DELETES the LARIS containers and database of that Docker at the end.
#   <shell> -File tests/enterprise_lifecycle.ps1 -Release <laris-2026.0.10.BETA.tar.gz> -PublicKey <key> -Licence <file> [-Quick]     -Quick leaves out the second rebuild
param([string]$Release, [string]$PublicKey, [string]$Licence, [switch]$Quick)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'only for a throwaway CI machine: it deletes the LARIS database' }
$Shell = (Get-Process -Id $PID).Path; $Api = 'http://127.0.0.1:5000'; $Pw = 'a-Long-unusual-passphrase-42'
function Laris { Write-Host "--- laris.ps1 $args" -ForegroundColor Cyan; & $Shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File enterprise/laris.ps1 @args | Out-Host; $script:Code = $LASTEXITCODE }
function Good { Laris @args; if ($Code) { throw "failed: laris.ps1 $args" } }
function Refused { Laris @args; if (-not $Code) { throw "was accepted: laris.ps1 $args" } }
function Must([string]$what, $ok) { if (-not $ok) { throw "WRONG: $what" }; Write-Host "ok  $what" -ForegroundColor Green }
function Call([string]$path, $body, [string]$token) {
    $h = @{}; if ($token) { $h.Authorization = "Bearer $token" }
    Invoke-RestMethod "$Api$path" -Method Post -ContentType 'application/json' -Body ([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -Compress $body))) -Headers $h -TimeoutSec 60
}
function SignIn([string]$user, [string]$pw) { try { (Call '/api/login' @{ username = $user; password = $pw }).token } catch { '' } }
function Ver { (Get-Content VERSION -TotalCount 1).Trim() }

$shop = "Kedai $([char]0x660E) & Sons"
$env:LARIS_BUSINESS = $shop; $env:LARIS_OWNER_NAME = "Aminah O'Neil"; $env:LARIS_OWNER_PASSWORD = $Pw; $env:LARIS_LICENCE_KEY = (Get-Content $Licence -TotalCount 1).Trim()
Good install -Yes -NoTls -Offline -PublicKey $PublicKey -OwnerUser ciowner -OwnerEmail owner@ci.example.test
$env:LARIS_BUSINESS = $env:LARIS_OWNER_NAME = $env:LARIS_OWNER_PASSWORD = $env:LARIS_LICENCE_KEY = $null
Refused install -Yes -NoTls -Offline -PublicKey $PublicKey -OwnerEmail owner@ci.example.test
$t = SignIn 'ciowner' $Pw
Must 'the owner can sign in' $t
$l = Invoke-RestMethod "$Api/api/license" -Headers @{ Authorization = "Bearer $t" } -TimeoutSec 60
Must 'setup put the Enterprise key in by itself' ($l.status -eq 'active' -and $l.plan -eq 'enterprise')
$env:PW = $Pw; python (Join-Path $PSScriptRoot enterprise_2fa.py) $Api ciowner; $e = $LASTEXITCODE; $env:PW = $null
Must 'an authenticator app of any maker works here, and a new device waits' ($e -eq 0)
Must 'nobody gets in from an unknown device' (-not (SignIn 'ciowner' $Pw))
$l = & $Shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File enterprise/laris.ps1 devices; $l | Out-Host
$id = [regex]::Match(($l -join "`n"), '(?m)^  ([0-9a-f]{8})  waiting').Groups[1].Value
Good devices approve $id
Good devices off
Must 'any device may sign in again' (SignIn 'ciowner' $Pw)
$name = & docker exec laris-db-1 psql -U laris -d laris -Atc "select encode(convert_to(coalesce(display_name, name), 'UTF8'), 'hex') from tenants"
Must 'the business name arrived in its own alphabet' ("$name".Trim() -eq -join ([Text.Encoding]::UTF8.GetBytes($shop) | ForEach-Object { $_.ToString('x2') }))

Good status
$seen = & $Shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File enterprise/laris.ps1 doctor
$seen | Out-Host
Must 'doctor passes and its findings from inside LARIS arrive' ($LASTEXITCODE -eq 0 -and ($seen -match '^\[PASS\] business separation'))
Good doctor -Bundle
$secret = [regex]::Match((Get-Content .env -Raw), "(?m)^SECRET_KEY='(.+)'").Groups[1].Value
Must 'the support files hold no secret' ((Get-ChildItem laris-diagnostics-*.zip) -and -not (Select-String -Path laris-diagnostics-*-log.txt -SimpleMatch $secret))
Good config set LOG_LEVEL DEBUG
Must 'a setting is saved' ((Get-Content .env) -contains "LOG_LEVEL='DEBUG'")
Good config unset LOG_LEVEL

$env:LARIS_USER = "Aminah O'Neil"; $env:LARIS_SIGNIN = 'boss'; $env:LARIS_NEW_PASSWORD = "$Pw-new"
Good reset-owner
$env:LARIS_USER = $env:LARIS_SIGNIN = $env:LARIS_NEW_PASSWORD = $null
Must 'the new password works and the old one does not' ((SignIn 'boss' "$Pw-new") -and -not (SignIn 'ciowner' $Pw))

# a backup, a change, and the backup put back
Good backup
if ($env:OS -ne 'Windows_NT') { & sudo chmod -R a+rwX backups }  # on Linux the dumps belong to the container's root
$usb = Join-Path ([IO.Path]::GetTempPath()) 'usb disk'; [void](New-Item -ItemType Directory -Force $usb)
Good places add folder 'Shop USB' -Path $usb -What 'files,settings' -At '03:00,15:30' -Days 'mon,fri'
Good places change 'Shop USB' -Move first
Good places test 'Shop USB'
Must 'an encrypted copy is in the folder' (@(Get-ChildItem $usb -Filter 'laris-*.enc').Count -ge 2)
Good places remove 'Shop USB'
Must 'the folder is free again' (-not (Select-String -LiteralPath .env -Pattern 'BACKUP_FOLDER' -Quiet))
Good chats
$env:LARIS_VALUE = 'nonsense'; Refused chats telegram; $env:LARIS_VALUE = $null
Good chats whatsapp off
Good limits -Cores 1 -Memory 3 -Disk 50 -At 80
foreach ($s in 'app', 'db') { $n = docker compose exec -T $s nproc; Must "one core is all $s gets ($n)" ("$n".Trim() -eq '1') }  # asked inside, where it counts
$n = docker inspect -f '{{.HostConfig.Memory}}' (docker compose ps -q app); Must "and its memory ($n)" ("$n" -eq '1610612736')
Refused limits -Cores 999
Good limits -Cores 0 -Memory 0 -Disk 0
$n = docker compose exec -T app nproc; Must "all cores again ($n)" ([int]"$n" -gt 1)
if (-not $Quick) {  # not in WSL, where the containers' "computer itself" is WSL and not Windows
    $ai = Start-Process python -ArgumentList ('"' + (Join-Path $PSScriptRoot ai_stand_in.py) + '"'), '8901' -PassThru; Start-Sleep 2
    $env:LARIS_VALUE = 'wrongwrong'; Refused ai add 'Office AI' -Url http://localhost:8901/v1 -Text small
    $env:LARIS_VALUE = 'cikeycikey'; Good ai add 'Office AI' -Url http://localhost:8901/v1 -Text small -Photo eyes -Limit 50
    $env:LARIS_VALUE = $null
    Good ai test 'Office AI'
    Must 'the AI service is in the list' ((& $Shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File enterprise/laris.ps1 ai -Json | Out-String) -match '"name": ?"Office AI"')
    Good ai remove 'Office AI'
    Stop-Process $ai -ErrorAction SilentlyContinue
}
if ($env:OS -ne 'Windows_NT') { & sudo chmod -R a+rwX backups }
$dump = (Get-ChildItem backups/laris-2*.sql.gz | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
[void](& docker exec laris-db-1 psql -U laris -d laris -c "update users set username = 'changed' where username = 'boss'")
Must 'the change is there' (SignIn 'changed' "$Pw-new")
Refused restore $dump -Yes
Good restore $dump -Yes -ConfirmWord restore
Must 'the backup is back' ((SignIn 'boss' "$Pw-new") -and -not (SignIn 'changed' "$Pw-new"))

# updates
$bad = Join-Path (Split-Path $Release) 'bad.tar.gz'
Copy-Item $Release $bad; Copy-Item "$Release.sig" "$bad.sig"; [IO.File]::AppendAllText($bad, 'x')
$seen = & $Shell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File enterprise/laris.ps1 update $bad -Yes
$seen | Out-Host
Must 'a changed file is refused because of its signature' ($LASTEXITCODE -ne 0 -and "$seen" -match 'REFUSED: the file does not match' -and (Ver) -eq '2026.0.10.ALPHA')
Good update $Release -Yes
Must 'the update is installed' ((Ver) -eq '2026.0.10.BETA' -and (SignIn 'boss' "$Pw-new"))
Refused update $Release -Yes
[void](& docker exec laris-db-1 psql -U laris -d laris -c "update users set username = 'after' where username = 'boss'")
if ($env:OS -ne 'Windows_NT') { & sudo chmod -R a+rwX backups }
Good rollback -Yes -WithData
Must 'back on the old version with the old data' ((Ver) -eq '2026.0.10.ALPHA' -and (SignIn 'boss' "$Pw-new"))
if (-not $Quick) { Good security -Yes; Must 'LARIS runs after the security update' (SignIn 'boss' "$Pw-new") }

# removing
Refused uninstall -Yes
Good uninstall -Yes -KeepData -ConfirmWord uninstall
Must 'nothing runs, the data is kept' (-not (& docker ps -q --filter name=laris) -and ((& docker volume ls -q) -contains 'laris_db'))
Good start
Must 'Start brings everything back' (SignIn 'boss' "$Pw-new")
Good uninstall -Yes -ConfirmWord uninstall
$last = Get-ChildItem $HOME -Directory -Filter 'laris-final-backup-*' | Select-Object -First 1
Must 'the database is gone and the last backup is there' (-not ((& docker volume ls -q) -contains 'laris_db') -and (Get-Item (Join-Path $last.FullName 'laris.sql.gz')).Length -gt 1000 -and -not (Test-Path .env))
Write-Host 'ALL GOOD' -ForegroundColor Green
