# Drives the LARIS Enterprise window (enterprise/windows/laris-gui.ps1) with a stand-in for win.py, and checks what it shows and what it runs.
#   powershell -NoProfile -ExecutionPolicy Bypass -STA -File tests\enterprise_gui.ps1 [-Docker] [-Shots folder]    -Docker: the Docker edition; -Shots also saves a picture of every page
param([string]$Shots = '', [switch]$Docker)
$TestDocker = [bool]$Docker
$ErrorActionPreference = 'Stop'
$tmp = Join-Path ([IO.Path]::GetTempPath()) "laris gui $([guid]::NewGuid().ToString('N').Substring(0,8))"  # with a space, as in a real install
New-Item -ItemType Directory "$tmp\versions\2026.0.11.ALPHA\enterprise", "$tmp\backups" | Out-Null
Copy-Item "$PSScriptRoot\..\enterprise\windows" "$tmp\versions\2026.0.11.ALPHA\enterprise" -Recurse
Copy-Item "$PSScriptRoot\fixtures\ai_control.json" "$tmp\ai_control.json"
Copy-Item "$PSScriptRoot\..\enterprise\CHANGELOG.md" "$tmp\versions\2026.0.11.ALPHA\enterprise"
[IO.File]::WriteAllText("$tmp\versions\2026.0.11.ALPHA\VERSION", '2026.0.11.ALPHA')
if (-not $TestDocker) { New-Item -ItemType File -Force "$tmp\versions\2026.0.11.ALPHA\runtime\python.exe" | Out-Null }  # what tells the editions apart
# the stand-in records its arguments and the environment it was given, then answers like the real tool
[IO.File]::WriteAllText("$tmp\fake.ps1", @'
$e = [ordered]@{ args = $args }
foreach ($k in 'LARIS_LICENCE_KEY','LARIS_BUSINESS','LARIS_OWNER_NAME','LARIS_OWNER_PASSWORD','LARIS_VALUE','LARIS_VALUE2','LARIS_NEW_PASSWORD','OFFSITE_SECRET') { $e[$k] = [Environment]::GetEnvironmentVariable($k) }
[IO.File]::AppendAllText("$PSScriptRoot\calls.txt", (ConvertTo-Json -Compress $e) + "`n")
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
$mode = if (Test-Path "$PSScriptRoot\mode.txt") { Get-Content "$PSScriptRoot\mode.txt" } else { '' }
switch ($args[0]) {
  'check' { if ($mode -eq 'nodocker') { '[{"level":"FAIL","name":"Docker","message":"Docker Desktop is not installed.","fix":"Install it.","action":"get-docker"}]' } elseif ($mode -eq 'busy') { '[{"level": "FAIL", "name": "Port 5000", "message": "Another program on this computer already uses port 5000.", "fix": "Close that program."}]' } else { '[{"level": "PASS", "name": "Disk", "message": "80 GB free.", "fix": ""}, {"level": "WARN", "name": "Memory", "message": "This computer has 3.2 GB of memory.", "fix": "LARIS will be slow."}]' } }
  'status' { $u = if ($mode -eq 'newer') { '2026.0.11.BETA' } else { '' }; $w = if ($mode -eq 'online') { '2026.0.12' } else { '' }; $v = if ($mode -eq 'otherversion') { '2026.0.12.ALPHA' } else { '2026.0.11.ALPHA' }; $r = if ($mode -eq 'ahead') { '2026.0.10.ALPHA' } else { '' }; "{`"version`": `"$v`", `"channel`": `"release`", `"release`": `"$r`", `"path`": true, `"installed`": true, `"newest`": `"$w`", `"looked`": `"2026-12-25T10:00`", `"auto`": false, `"auto_at`": `"02:00`", `"clock`": `"20:41 (UTC+08:00)`", `"finished`": true, `"url`": `"https://laris.example.com`", `"docker`": true, `"startup`": `"signin`", `"running`": true, `"ready`": true, `"previous`": `"1.9.0`", `"update`": `"$u`", `"whose`": {`"business`": `"SAMPLE Kedai Ali`", `"owner`": `"Ali O'Neil`", `"email`": `"ali@example.com`", `"plan`": `"enterprise`", `"key`": `"Ab12x_`", `"more`": 0, `"text`": `"SAMPLE Kedai Ali`"}}" }
  'update' { if ($args -contains '--download') { '100 of 440 MB'; '440 of 440 MB'; "FILE $PSScriptRoot\updates\LARIS-Enterprise-2026.0.12.exe" } elseif ($mode -eq 'updatefails') { '== 1/4 Checking the signature'; '== 4/4 Starting version 2026.0.12'; 'ERROR: The new version did not start. LARIS runs version 2026.0.11.ALPHA as before.'; exit 1 } }
  'channel' { if ($args -contains '--now') { 'Your data was copied and compared. That version has no place for these, so they stay in the backup only: tenants.sample: 1 values' } }
  'licence' { if ($args -notcontains '--owner' -and $args -notcontains '-Owner') { 'ERROR: this key was issued to siti@example.com, and no owner here has that address. The owners here: Ali.'; exit 1 }; 'SAMPLE Kedai Ali now uses the Enterprise licence of siti@example.com.' }
  'overview' { '{"rows":[{"level":"ok","name":"Licence","text":"Enterprise, until 3 Jan 2028, 739 days left. 3 of 50 people.","go":""},{"level":"ok","name":"Database","text":"48 MB","go":""},{"level":"warn","name":"Backups","text":"Last one 25 Dec 2026, 03:00. They stay on this computer only: if it breaks, they are lost with it.","go":"Backups"},{"level":"warn","name":"Version","text":"2026.0.11.ALPHA. Version 2026.0.12 is out.","go":"Updates"},{"level":"ok","name":"Disk","text":"LARIS uses 1.1 GB (program 610 MB, database 480 MB, backups 9 MB). 120.4 GB free on this disk.","go":""},{"level":"ok","name":"Running since","text":"24 Dec 2026, 09:12 (25 hours). It starts again when you sign in to Windows.","go":""},{"level":"warn","name":"Log","text":"1 error and 1 warning since LARIS started.","go":"Console"}],"log":["2026-12-25 10:01:07 WARNING laris: slow answer","2026-12-25 10:02:11 ERROR laris: it broke"]}' }
  'install' { '== 1/5 Checking this computer'; '== 3/5 Creating the database'; if ($mode -eq 'fail') { 'ERROR: The database could not be created.'; exit 1 }; [IO.File]::WriteAllText("$PSScriptRoot\.installed", '2026.0.11.ALPHA') }
  'logs' { if ($args -contains '--follow' -or ($args -contains '-Yes' -and $args -notcontains '-NoFollow')) { 'INFO:     GET /ready 200'; 'ERROR:    it broke'; '  File "x.py"'; Start-Sleep -Milliseconds 600; "and one more, pid $PID"; Start-Sleep 60 } else { 'an old line' } }
  'signin' {
    'OPEN https://laris.test/#/installer?code=BCDF-GHJK'
    if ($mode -eq 'waiting') { Start-Sleep 60 }
    if ($mode -eq 'refused') { 'ERROR: You pressed No in the browser, so nothing was changed.'; exit 1 }
    $key = $mode -ne 'nokey'
    'SIGNED {"email":"siti@example.com","name":"Siti","business":"SAMPLE Kedai Siti","plan":' + $(if ($key) { '"Enterprise","seats":50,"until":"2028-01-03"' } else { 'null,"seats":null,"until":null' }) + ',"found":' + "$key".ToLower() + '}'
    if ($mode -eq 'installed') { 'ERROR: this key was issued to siti@example.com, and no owner here has that address. The owners here: Ali.'; exit 1 }
  }
  'usage' { '{"disk":[{"key":"program","name":"Program","bytes":1181116006},{"key":"database","name":"Database","bytes":50331648},{"key":"backups","name":"Backups on this computer","bytes":60000000},{"key":"logs","name":"Logs and the rest","bytes":3145728}],"free":442381631488,"total":1023279099904,"rows":18240,"data":[{"key":"files","name":"Photos and files","bytes":31457280},{"key":"records","name":"Quotes, orders, customers and other records","bytes":9437184},{"key":"chats","name":"Customer messages","bytes":0},{"key":"history","name":"Activity log","bytes":5242880}],"places":[{"name":"This computer","kind":"here","on":true,"ok":true,"last_ok":"2026-12-26T03:00:05","next":"2026-12-27T03:00","bytes":60000000,"copies":12,"limit":null},{"name":"Shop USB","kind":"folder","on":true,"ok":false,"error":"the folder is not there","last_ok":null,"next":"2026-12-28T03:00","bytes":null,"copies":null,"limit":null},{"name":"SAMPLE bucket","kind":"s3","on":true,"ok":true,"last_ok":"2026-12-26T03:00:05","next":"2026-12-27T03:00","bytes":408944640,"copies":31,"limit":1073741824}],"limits":' + $(if ($mode -eq 'over') { '{"now":{"at":"2026-12-26T10:00:00+00:00","cpu":1.9,"memory":1181116006,"disk":60000000},"machine":{"cores":8,"memory":17179869184,"disk":1023279099904,"free":442381631488},"limits":{"cores":2,"memory":4,"disk":0,"at":80},"to":{"telegram":true,"whatsapp":"60123456789","email":["ali@example.com"],"hook":"hooks.slack.com"},"open":[{"what":"cpu","text":"LARIS has been using 1.9 of 2 processor cores for 5 minutes, so it may be slow.","since":"2026-12-26T10:00:00+00:00"}]}' } else { '{"now":{},"machine":{"cores":8,"memory":17179869184,"disk":1023279099904,"free":442381631488},"limits":{"cores":0,"memory":0,"disk":0,"at":90},"to":{"telegram":false,"whatsapp":null,"email":[],"hook":null},"open":[]}' }) + '}' }
  'places' { if ($args[1] -like '-*json') { '{"key":true,"places":[{"id":"here","kind":"here","name":"This computer","where":"","on":true,"at":[],"days":[],"what":["files"],"keep":90,"ok":true,"error":null,"last_ok":"2026-12-26T03:00:05","bytes":60000000,"copies":12},{"id":"folder1","kind":"folder","name":"Shop USB","where":"E:\\laris","on":true,"at":["03:00","15:30"],"days":["mon","fri"],"what":["settings"],"keep":30,"ok":false,"error":"the folder E:\\laris is not there. Is the disk plugged in, or the network drive connected?","last_ok":"2026-12-25T15:30:05","bytes":1200000,"copies":9},{"id":"s31","kind":"s3","name":"SAMPLE bucket","where":"sample-shop/laris","on":true,"at":[],"days":[],"what":["files"],"keep":90,"ok":true,"error":null,"last_ok":"2026-12-26T03:00:05","bytes":60000000,"copies":12}]}' } else { 'done' } }
  'aitools' {
    if ($args[1] -like '-*json') { Get-Content "$PSScriptRoot\ai_control.json" -Raw -Encoding utf8 }
    elseif ($args[1] -eq 'add') { 'Claude is added.'; ''; 'This key is shown once. Paste one of these into the AI tool:'; ''; 'Claude Code, in a command window:'; '  claude mcp add laris-server --scope user --env LARIS_AI_KEY=lai_sample -- cmd /c "C:\LARIS Enterprise\laris.cmd" mcp'; ''; 'Another AI tool that takes MCP servers, in its settings file:'; '  {"mcpServers":{"laris-server":{}}}' }
  }
  'ai' {
    if ($args[1] -like '-*json') { if ($mode -eq 'noai') { '{"services":[],"warnings":[]}' } else { '{"services":[{"id":"laris-cloud","name":"LARIS Cloud","url":"https://larisniaga.com/api/cloud/v1","has_key":true,"on":true,"near":false,"text":"chosen by LARIS","photo":"chosen by LARIS","voice":"chosen by LARIS","limit":500,"warn":400,"used":500,"failed":0,"error":null},{"id":"ollama","name":"Office AI","url":"http://localhost:11434/v1","has_key":false,"on":true,"near":true,"text":"qwen3:8b","photo":"","voice":"","limit":0,"warn":0,"used":12,"failed":3,"error":"it could not be reached"}],"warnings":[]}' } }
    elseif ($args[1] -eq 'models') { 'gemma3:12b'; 'qwen3:8b' }
    elseif ($args[1] -eq 'add' -and $mode -eq 'badkey') { 'Trying it:'; 'ERROR: Nothing was changed: messages with x: it refused the key. Save it all the same with --anyway.'; exit 1 }
  }
  'chats' {
    if ($args -contains 'new') { 'OPEN https://t.me/LarisNiagaBot?start=own_SAMPLE2345'; if ($mode -eq 'waiting') { Start-Sleep 60 }; if ($mode -eq 'toolate') { 'ERROR: That link is no longer good. Start again.'; exit 1 }; exit 0 }
    if ($args[1] -like '-*json') {
      $wa = if ($mode -eq 'nochats') { '{"connected":false,"can_receive":false}' } else { '{"connected":true,"readable":true,"number":"+60 12-345 6789","name":"SAMPLE Kedai Ali","heard_at":null,"verify_token":"sample-verify",' + $(if ($mode -eq 'chathook') { '"can_receive":true,"callback":"https://kedai-ali.larisniaga.test/webhooks/whatsapp/b/sample"}' } else { '"can_receive":false,"callback":null}' }) }
      $tg = if ($mode -eq 'nochats') { '{"connected":false,"username":null,"works":null,"error":null}' } elseif ($mode -eq 'threebots') { $b = '{"connected":true,"username":"kedai_ali_bot","works":true,"error":null'; $b + ',"most":10,"bots":[' + $b + '},' + $b.Replace('ali_bot', 'ali_klang_bot') + '},' + $b.Replace('ali_bot', 'ali_jb_bot') + '}]}' } elseif ($mode -eq 'chathook') { '{"connected":true,"username":"kedai_ali_bot","works":false,"error":"Telegram refused the token. Connect the bot again."}' } else { '{"connected":true,"username":"kedai_ali_bot","works":true,"error":null}' }
      '{"businesses":[{"name":"SAMPLE Kedai Ali","telegram":' + $tg + ',"whatsapp":' + $wa + '}' + $(if ($mode -eq 'chathook') { ',{"name":"SAMPLE Kedai Siti","telegram":{"connected":false},"whatsapp":{"connected":false,"can_receive":true}}' }) + ']}'
    }
    elseif ($mode -eq 'badbot') { 'ERROR: Telegram does not accept that token. Check it in BotFather and try again.'; exit 1 }
  }
  'doctor' { '[PASS] LARIS: running.'; '[FAIL] backups: There is no database backup from the last 36 hours.'; '       fix: laris.cmd logs backup'; '[WARN] email: Email is off.'; '       fix: laris.cmd config set MAILTRAP_API_TOKEN <token>'; exit 1 }
}
exit 0
'@)
$env:LARIS_PS_SOURCE_ONLY = '1'; $env:LARIS_ENGINE = "$tmp\fake.ps1"; $env:LARIS_HOME = $tmp
. "$tmp\versions\2026.0.11.ALPHA\enterprise\windows\laris-gui.ps1"
$script:Said = @()
function Ask-YesNo([string]$t) { $script:Said += $t; $true }  # no message boxes in a test
function Open-Site([string]$url) { $script:Opened = $url }
function Open-Laris([string]$url) { $script:Opened = $url }
function Restart-Window([string]$say = '', [string]$more = '') { $script:Relaunched += , @($say, $more); $env:LARIS_OPENED = 1 + [int]$env:LARIS_OPENED; Set-Compact $false; Show-Panel }  # no second window in a test
$script:Relaunched = @()
$bad = 0
function Check([string]$what, [bool]$good) { if ($good) { "ok    $what" } else { $script:bad++; "WRONG $what" } }
function Wait-Idle { $end = (Get-Date).AddSeconds(30); while ($Job) { if ((Get-Date) -gt $end) { throw "stuck in: $($Job.Title)" }; $f = New-Object Windows.Threading.DispatcherFrame; [void]$Window.Dispatcher.BeginInvoke([Windows.Threading.DispatcherPriority]::Background, [Action] { $f.Continue = $false }.GetNewClosure()); [Windows.Threading.Dispatcher]::PushFrame($f); Start-Sleep -Milliseconds 30 } }
function Press($b) { $b.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent))); Wait-Idle }
function Calls { @([IO.File]::ReadAllLines("$tmp\calls.txt") | ForEach-Object { $_ | ConvertFrom-Json }) }
function Last([string]$cmd) { Calls | Where-Object { $_.args[0] -eq $cmd } | Select-Object -Last 1 }
function Shown($e) { $e.Visibility -eq 'Visible' }
function Go([string]$tag) { $Ui.NavList.SelectedItem = $Ui.NavList.Items | Where-Object { $_.Tag -eq $tag } }
function Texts($p) { foreach ($c in $p.Children) { if ($c -is [Windows.Controls.TextBlock]) { $c.Text } elseif ($c.Children) { Texts $c } } }
$n = 0
function Shot([string]$name) {
    if (-not $Shots) { return }
    New-Item -ItemType Directory -Force $Shots | Out-Null
    $Window.UpdateLayout(); $w = $Window.Content
    $r = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]($w.ActualWidth * 1.5)), ([int]($w.ActualHeight * 1.5)), 144, 144, ([Windows.Media.PixelFormats]::Pbgra32)
    $v = New-Object Windows.Media.DrawingVisual; $c = $v.RenderOpen(); $rect = New-Object Windows.Rect 0, 0, $w.ActualWidth, $w.ActualHeight
    $brush = New-Object Windows.Media.VisualBrush $w; $brush.ViewboxUnits = 'Absolute'; $brush.Viewbox = $rect  # not the size of a long text inside
    $c.DrawRectangle([Windows.Media.Brushes]::White, $null, $rect); $c.DrawRectangle($brush, $null, $rect); $c.Close(); $r.Render($v)
    $e = New-Object Windows.Media.Imaging.PngBitmapEncoder; $e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($r))
    $script:n++; $f = [IO.File]::Create((Join-Path (Resolve-Path $Shots) ('{0:00}-{1}.png' -f $n, $name))); $e.Save($f); $f.Close()
}
try {
    if ($Shots) { $Window.WindowStartupLocation = 'Manual'; $Window.Left = -3000; $Window.ShowInTaskbar = $false; $Window.ShowActivated = $false; $Window.Show() }

    # the wizard
    'busy' | Set-Content "$tmp\mode.txt"
    Start-Window; Wait-Idle; Shot 'check-busy'
    Check 'port 5000 is taken: Next is off and it says what to do' (-not $Ui.BtnNext.IsEnabled -and (Texts $Ui.CheckList) -contains 'Close that program.')
    Check 'the window knows its edition' ($Docker -eq $TestDocker -and $Ui.SecurityBox.Visibility -eq $(if ($TestDocker) { 'Visible' } else { 'Collapsed' }))
    if ($TestDocker) {
        'nodocker' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnRecheck; Shot 'check-no-docker'
        Check 'no Docker: the download is offered' (-not $Ui.BtnNext.IsEnabled -and (Shown $Ui.BtnGetDocker))
    }
    '' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnRecheck; Shot 'check-ok'
    Check 'a warning does not block' ($Ui.BtnNext.IsEnabled -and -not (Shown $Ui.BtnGetDocker))
    Press $Ui.BtnNext; Shot 'signin'; Press $Ui.BtnNext
    Check 'Next without signing in says so' ($Page -eq 'Licence' -and $Ui.FormError.Text -like 'Sign in first*')
    'waiting' | Set-Content "$tmp\mode.txt"
    $Ui.BtnSignin.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent)))
    $end = (Get-Date).AddSeconds(20); while (-not $Ui.SigninCode.Text -and (Get-Date) -lt $end) { Start-Sleep -Milliseconds 100; Step-Job }
    Shot 'signin-waiting'
    Check 'signing in opens the browser and shows the same code' ($script:Opened -ceq 'https://laris.test/#/installer?code=BCDF-GHJK' -and $Ui.SigninCode.Text -ceq 'BCDF-GHJK' -and $Ui.Pages.IsEnabled)
    Press $Ui.BtnSigninStop
    Check 'waiting can be stopped' (-not $Job -and -not (Shown $Ui.SigninBox) -and -not (Shown $Ui.BtnSigninStop))
    'refused' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnSignin
    Check 'a No in the browser is said here' ($Ui.SigninText.Text -like 'You pressed No*' -and -not $Account)
    'nokey' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnSignin; Shot 'signin-no-key'
    Check 'an account without a key: No licence key found' ($Ui.SigninTitle.Text -ceq 'No licence key found for siti@example.com' -and (Shown $Ui.AskBox))
    '' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnSignin; Shot 'signin-done'
    Check 'an account with a key fills in the rest' ($Ui.SigninText.Text -like '*Enterprise, 50 people, until 3 Jan 2028*' -and $Ui.InBusiness.Text -eq 'SAMPLE Kedai Siti' -and $Ui.InOwner.Text -eq 'Siti')
    Press $Ui.BtnNext
    Check 'and nothing more is asked about the licence' ($Page -eq 'Business')
    Press $Ui.BtnBack; $script:Account = $null; $Ui.InBusiness.Text = ''; $Ui.InOwner.Text = ''; $Ui.InEmail.Text = ''; Show-If $Ui.AskBox $true; Show-If $Ui.SigninBox $true
    $Ui.ByHand.IsExpanded = $true; Press $Ui.BtnNext; Shot 'licence-error'
    Press $Ui.BtnAskLicence
    Check 'without a licence there is a way to ask for one' ($script:Opened -like 'https://*#/enterprise/ask')
    Press $Ui.BtnMailLicence
    Check 'also by email' ($script:Opened -like "mailto:$($Ui.OutMail.Text)*subject=LARIS%20Enterprise%20licence*" -and $script:Opened -notmatch '\s')
    Check 'an empty key is refused' ($Page -eq 'Licence' -and (Shown $Ui.FormError))
    $Ui.InKey.Text = " MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY= "; $Ui.InEmail.Text = 'nobody'
    Press $Ui.BtnNext
    Check 'a bad email is refused' ($Page -eq 'Licence')
    $Ui.InFirstLicence.Text = 'LARIS1.abc'; $Ui.InEmail.Text = 'owner@example.com'; Press $Ui.BtnNext
    Check 'half a licence key is refused' ($Page -eq 'Licence')
    $k = 'LARIS1.' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"email":"owner@example.com"}')).TrimEnd('=').Replace('+', '-').Replace('/', '_') + '.sig'
    $Ui.InEmail.Text = ''; $Ui.InFirstLicence.Text = $k
    Check 'the address is read from the key' ($Ui.InEmail.Text -ceq 'owner@example.com')
    Press $Ui.BtnNext
    Press $Ui.BtnNext
    Check 'an empty business name is refused' ($Page -eq 'Business')
    $shop = "Kedai $([char]0x660E) & Sons 100%"  # another alphabet and characters a command line would trip over
    $Ui.InBusiness.Text = $shop; $Ui.InOwner.Text = "Aminah O'Neil"; Shot 'business'; Press $Ui.BtnNext
    $Ui.RbDomain.IsChecked = $true; $Ui.InDomain.Text = 'https://laris.example.com'; Shot 'address'; Press $Ui.BtnNext
    Check 'an address with https:// is refused' ($Page -eq 'Address')
    $Ui.InDomain.Text = 'laris.example.com'; Press $Ui.BtnNext; Shot 'review'
    Check 'the review shows the choices' (((Texts $Ui.ReviewGrid) -contains $shop) -and ((Texts $Ui.ReviewGrid) -contains 'https://laris.example.com'))
    'fail' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnNext; Shot 'install-failed'
    Check 'a failed install says why and offers to try again' ($Page -eq 'Work' -and $Ui.WorkError.Text -like 'The database could not be created.*' -and $Ui.BtnNext.Content -eq '_Try again')
    Check 'every step of the install is listed, with the one that failed' (((Texts $Ui.WorkSteps) -join '|') -eq 'Done|Checking this computer|Stopped|Creating the database')
    '' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnNext; Shot 'done'
    $c = Last 'install'
    Check 'install succeeds the second time' ($Page -eq 'Done')
    Check 'the taskbar can tell it from PowerShell, by the name its shortcut has' ((Set-AppId 'LARIS.Enterprise.Test') -eq 0 -and (Get-Content "$PSScriptRoot\..\enterprise\windows\setup.iss" -Raw) -like '*AppUserModelID: "LARIS.Enterprise";*')
    Check 'the setup has the grey icon, LARIS the green one' ($Window.Icon.Decoder.ToString() -like '*laris-setup.ico')
    Check 'names arrive unharmed' ($c.LARIS_BUSINESS -ceq $shop -and $c.LARIS_OWNER_NAME -ceq "Aminah O'Neil")
    Check 'the address and key are passed on' (($c.args -join ' ') -like "*$(if ($TestDocker) { '-PublicKey MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY= -Domain' } else { '--public-key MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY= --domain' }) laris.example.com*")
    Check 'the password is strong, shown, and not on the command line' ($Ui.OutPassword.Text -cmatch '^([a-z2-9]{5}-){3}[a-z2-9]{5}$' -and $c.LARIS_OWNER_PASSWORD -ceq $Ui.OutPassword.Text -and ($c.args -join ' ') -notlike "*$($Ui.OutPassword.Text)*")
    Check 'the password is not in the details' ($Ui.LogBox.Text -notlike "*$($Ui.OutPassword.Text)*")

    # the control panel
    [IO.File]::WriteAllText("$tmp\backups\laris-20261223-010203.sql.gz", 'x' * 3000)
    [IO.File]::WriteAllText("$tmp\.env", "A='1'`n")
    if (-not $TestDocker) {
        Press $Ui.BtnDoneStart
        Check 'setup offers to start with the computer' (((Last 'startup').args -join ' ') -eq 'startup boot' -and $Ui.DoneStartText.Text -like 'Done:*' -and -not (Shown $Ui.BtnDoneStart))
    }
    Press $Ui.BtnNext
    Check 'Open LARIS opens the address and moves on' ($script:Opened -eq 'https://laris.example.com' -and $Page -eq 'Home' -and -not $Ui.OutPassword.Text)
    Shot 'home'
    Check 'the overview lists licence, disk, backups and what needs a look' ($Ui.FactList.Children.Count -eq 7 -and (Shown $Ui.FactsBox) -and (Shown $Ui.TroubleBox) -and (Texts $Ui.FactList) -contains 'Look at this')
    $Ui.FactList.Children[2].Children[1].RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent)))
    Check 'and takes you to the page for it' ($Page -eq 'Backups')
    $Ui.NavList.SelectedIndex = 0; Wait-Idle
    Check 'running: Open and Stop, no Start' ((Shown $Ui.BtnOpen) -and -not (Shown $Ui.BtnStart) -and $Ui.BtnStop.IsEnabled)
    $i = 0
    foreach ($p in 'Home', 'Owner', 'Health', 'Updates', 'Usage', 'Backups', 'Ai', 'Control', 'Chats', 'Settings', 'Console', 'News', 'Remove') { $Ui.NavList.SelectedIndex = $i++; Check "the $p page opens" ($Page -eq $p -and (Shown $Ui["Page$p"])); if ($p -ne 'Home' -and $p -ne 'Health') { Shot $p.ToLower() } }
    Check 'What is new shows the version and its points' ((Texts $Ui.NewsList) -contains 'Build 2026.0.11.ALPHA' -and @(Texts $Ui.NewsList | Where-Object { $_[0] -eq [char]0x2022 }).Count -gt 20)
    Check 'no update is offered when there is none' (-not (Last 'switch'))
    'newer' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnRefresh
    Check 'a newer LARIS-Enterprise.exe asks, then updates, once' ($Said[-1] -like 'Update the LARIS of SAMPLE Kedai Ali from 2026.0.11.ALPHA to 2026.0.11.BETA?*' -and @(Calls | Where-Object { $_.args[0] -eq 'switch' }).Count -eq 1)
    Check 'and LARIS Enterprise opens again in the new version' ($Relaunched.Count -eq 1 -and $Relaunched[0][0] -like 'LARIS Enterprise is now 2026.0.11.BETA.*' -and (Shown $Ui.RailPanel))
    '' | Set-Content "$tmp\mode.txt"
    'installed' | Set-Content "$tmp\mode.txt"; Go 'Owner'; Press $Ui.BtnOwnerSignin; Shot 'owner-signin'
    Check 'signing in later: the owner here gets the address of that licence' ($Said[-1] -like '*siti@example.com*Ali O''Neil*' -and ((Calls)[-2].args -join ' ') -like "licence *wner Ali O'Neil*")
    '' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnOwnerSignin
    Check 'and a sign-in that fits says which licence is in use' ($Ui.OwnerSignin.Text -like '*Enterprise, 50 people, is in use.')
    Go 'Owner'; $who = @(Texts $Ui.OwnerGrid)
    Check 'whose LARIS this is stands beside every page and in the title' ($Ui.WhoseText.Text -eq 'SAMPLE Kedai Ali' -and $Window.Title -like '*SAMPLE Kedai Ali' -and $who -contains 'ali@example.com' -and $who -contains 'Enterprise, key ending in Ab12x_')
    $Ui.InLicence.Text = 'hello'; $before = @(Calls).Count; Press $Ui.BtnLicence
    Check 'what is not a key is refused' (-not (@(Calls) | Select-Object -Skip $before | Where-Object { $_.args[0] -eq 'licence' }) -and $Ui.JobText.Text -like '*LARIS1.*')
    $Ui.InLicence.Text = " LARIS1.abc`n.def "; Press $Ui.BtnLicence
    $c = Last 'licence'
    Check 'a key for another address asks, then gives the owner that address' ($Said[-1] -like '*siti@example.com*Ali O''Neil*' -and $c.LARIS_VALUE -ceq 'LARIS1.abc.def' -and ($c.args -join ' ') -like "licence *wner Ali O'Neil*" -and ($c.args -join ' ') -notlike '*LARIS1*' -and -not $Ui.InLicence.Text)
    Go 'Health'; Press $Ui.BtnDoctor; Shot 'health'
    Check 'problems are listed with their fix' ((Texts $Ui.HealthList) -contains 'Health check, Show recent log' -and (Texts $Ui.HealthList) -contains 'Fix')
    Check 'a setting to change is named' ((Texts $Ui.HealthList) -contains 'Settings, Settings by name, MAILTRAP_API_TOKEN')
    Go 'Usage'; Wait-Idle; Shot 'usage-full'; $u = (Texts $Ui.UsageBox) -join '|'
    Check 'Usage shows the disk, the database and every backup place' ($u -like '*On this computer: 1.2 GB*Database|*free on this disk*In the database: 18*240 records*nothing yet|Customer messages*Shop USB|No copy yet. Next one 28 Dec, 03:00.|The last try failed*SAMPLE bucket: 390 MB of 1.0 GB, 31 copies*' -and $Ui.DiskBar.Children.Count -eq 4 -and $Ui.DataBar.Children.Count -eq 3)
    Press $Ui.BtnUsagePlaces
    Check 'and leads to where the places are changed' ($Page -eq 'Backups')
    Check 'backups are listed' ($Ui.DumpList.Items.Count -eq 1 -and -not $Ui.BtnRestore.IsEnabled)
    $Ui.DumpList.SelectedIndex = 0; Press $Ui.BtnRestore
    Check 'restore asks first and passes a path with spaces' ($Said[-1] -like 'Put this backup back?*' -and (Last 'restore').args[1] -eq "$tmp\backups\laris-20261223-010203.sql.gz")
    $rows = @($Ui.PlaceList.Items | ForEach-Object { (Texts $_.Content) -join ' | ' })
    Check 'every backup place is listed with its times, contents and last copy' ($rows.Count -eq 3 -and $rows[1] -like 'Shop USB  -  E:\laris | On Mon, Fri at 03:00, 15:30. Records, settings. Kept 30 days. | The last try failed: *plugged in*' -and $rows[2] -like '*Once a day. Records, photos and files.*Last copy 26 Dec 2026, 03:00. 12 copies, 57 MB.')
    Check 'nothing to do to a place until one is chosen' (-not (Shown $Ui.PlaceButtons))
    $Ui.PlaceList.SelectedIndex = 0; Shot 'backup-places'
    Check 'this computer cannot be removed or paused' ((Shown $Ui.PlaceButtons) -and -not (Shown $Ui.BtnPlaceRemove) -and -not (Shown $Ui.BtnPlaceOff) -and -not (Shown $Ui.BtnPlaceUp))
    $Ui.PlaceList.SelectedIndex = 1; Press $Ui.BtnPlaceUp
    Check 'a place moves up, and stays chosen' (((Last 'places').args -join ' ') -notlike '*change*' -and @(Calls | Where-Object { ($_.args -join ' ') -match '^places change Shop USB --?move up' }).Count -eq 1 -and $Ui.PlaceList.SelectedItem.Tag.name -eq 'Shop USB')
    Press $Ui.BtnPlaceChange; Shot 'backup-change'
    Check 'changing starts from what it is now' ($Ui.InTimes.Text -eq '03:00, 15:30' -and @($Ui.DayRow.Children | Where-Object { $_.IsChecked }).Count -eq 2 -and $Ui.CkSettings.IsChecked -and -not $Ui.CkFiles.IsChecked -and $Ui.InKeep.Text -eq '30' -and -not (Shown $Ui.PlaceKind))
    $Ui.InTimes.Text = '25:00'; Press $Ui.BtnPlaceSave
    Check 'a time that does not exist is refused' ($Ui.JobText.Text -like 'Write the times*' -and (Shown $Ui.PlaceForm))
    $Ui.InTimes.Text = ''; $Ui.InPlace.Text = 'Office disk'; Press $Ui.BtnPlaceSave
    Check 'changes are sent, and the form closes' (@(Calls | Where-Object { ($_.args -join ' ') -match '^places change Shop USB --?at daily --?days mon,fri --?keep 30 --?what settings --?name Office disk' }).Count -eq 1 -and -not (Shown $Ui.PlaceForm))
    Press $Ui.BtnPlaceRemove
    Check 'removing asks first' ($Said[-1] -like 'Stop sending copies to Shop USB?*stay*')
    Press $Ui.BtnPlaceAdd
    Check 'a new place starts empty: every day, with photos' (-not $Ui.InPlace.Text -and $Ui.CkFiles.IsChecked -and @($Ui.DayRow.Children | Where-Object { $_.IsChecked }).Count -eq 7)
    $Ui.InPlace.Text = 'Office PC'; $Ui.InPlaceFolder.Text = 'Q:\no\such'; Press $Ui.BtnPlaceSave
    Check 'a folder that is not there is refused' ($Ui.JobText.Text -like 'Choose a folder*')
    $Ui.InPlaceFolder.Text = "$tmp\"; Press $Ui.BtnPlaceSave
    Check 'a folder with spaces arrives whole' (@(Calls | Where-Object { $_.args[1] -eq 'add' -and $_.args[2] -eq 'folder' -and $_.args[3] -eq 'Office PC' -and $_.args[5] -eq $tmp }).Count -eq 1)
    Press $Ui.BtnPlaceAdd; $Ui.RbPlaceCloud.IsChecked = $true; Shot 'backup-cloud'
    Check 'LARIS Cloud asks for nothing' ($Ui.InPlace.Text -eq 'LARIS Cloud' -and (Shown $Ui.PlaceCloudText) -and -not (Shown $Ui.PlaceFolderBox) -and -not (Shown $Ui.PlaceStorageBox))
    Press $Ui.BtnPlaceSave
    Check 'LARIS Cloud is added' (@(Calls | Where-Object { $_.args[1] -eq 'add' -and $_.args[2] -eq 'cloud' -and $_.args[3] -eq 'LARIS Cloud' }).Count -eq 1 -and -not (Shown $Ui.PlaceForm))
    Press $Ui.BtnPlaceAdd; $Ui.InPlace.Text = 'My bucket'; $Ui.RbStorage.IsChecked = $true; Shot 'backup-storage'; Press $Ui.BtnPlaceSave
    Check 'an empty storage form is refused' ($Ui.JobText.Text -like 'Fill in*')
    $Ui.InEndpoint.Text = 'https://s3.example.com'; $Ui.InBucket.Text = 'b'; $Ui.InAccess.Text = 'id'; $Ui.InSecret.Password = 'topsecret'; Press $Ui.BtnPlaceSave
    $c = Calls | Where-Object { $_.args[2] -eq 's3' } | Select-Object -Last 1
    Check 'the storage secret is not on the command line' ($c.OFFSITE_SECRET -eq 'topsecret' -and ($c.args -join ' ') -notlike '*topsecret*' -and -not $Ui.InSecret.Password)
    # AI services
    'noai' | Set-Content "$tmp\mode.txt"; Go 'Ai'; Wait-Idle; Shot 'ai-none'
    Check 'without AI services it says that nothing is sent' ((Shown $Ui.AiEmpty) -and $Ui.AiEmpty.Text -like '*nothing is sent anywhere*' -and -not (Shown $Ui.AiList) -and (Shown $Ui.BtnAiCloud))
    '' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnAiCloud
    Check 'LARIS Cloud is one click, and then the list shows' (@(Calls | Where-Object { ($_.args -join ' ') -like 'ai cloud*' }).Count -eq 1 -and $Ui.AiList.Items.Count -eq 2 -and -not (Shown $Ui.BtnAiCloud) -and -not (Shown $Ui.AiButtons))
    $t = $Ui.AiList.Items | ForEach-Object { Texts $_.Content }
    Check 'the list tells the order, the use, the limit and what is wrong' ($t -contains '1. LARIS Cloud  -  larisniaga.com/api/cloud/v1' -and $t -contains '500 calls this month of at most 500.' -and $t -contains 'Messages: qwen3:8b' -and $t -contains 'Did not work the last time: it could not be reached.')
    $Ui.AiList.SelectedIndex = 1; Shot 'ai-services'
    Press $Ui.BtnAiUp; Press $Ui.BtnAiTest; Press $Ui.BtnAiOff; Press $Ui.BtnAiTestAll
    $done = Calls | ForEach-Object { ($_.args -join ' ') -replace ' -Yes$', '' -replace ' --?(\w)', ' -$1' }
    Check 'its buttons do what they say' (@('ai change Office AI -move up', 'ai test Office AI', 'ai change Office AI -off', 'ai test' | Where-Object { $done -notcontains $_ }).Count -eq 0)
    Press $Ui.BtnAiChange; Shot 'ai-change'
    Check 'changing starts from what it is now' ($Ui.InAiName.Text -eq 'Office AI' -and $Ui.InAiText.Text -eq 'qwen3:8b' -and -not $Ui.InAiLimit.Text -and -not (Shown $Ui.AiKind))
    $Ui.InAiLimit.Text = 'many'; Press $Ui.BtnAiSave
    Check 'a limit that is no number is refused' ($Ui.JobText.Text -like 'A number of calls*' -and (Shown $Ui.AiForm))
    $Ui.InAiLimit.Text = '300'; $Ui.InAiName.Text = 'Back office'; Press $Ui.BtnAiSave
    $a = (Calls | Where-Object { $_.args[0] -eq 'ai' -and $_.args[1] -eq 'change' } | Select-Object -Last 1).args -join ' ' -replace ' --?(\w)', ' -$1'
    Check 'changes are sent, and the form closes' ($a -like 'ai change Office AI -url http://localhost:11434/v1 -text qwen3:8b -photo none -voice none -limit 0300 -warn 0 -name Back office*' -and -not (Shown $Ui.AiForm))
    Press $Ui.BtnAiAdd
    Check 'a new one starts with ILMU and its models' ($Ui.InAiName.Text -eq 'ILMU' -and $Ui.InAiPhoto.Text -eq 'ilmu-vision-v1.3' -and (Shown $Ui.AiKind))
    $Ui.AiPreset.SelectedIndex = 3; Press $Ui.BtnAiSave
    Check 'a service without a model is refused' ($Ui.InAiUrl.Text -eq 'http://localhost:11434/v1' -and $Ui.JobText.Text -like 'Choose at least one model*')
    Press $Ui.BtnAiModels
    Check 'it lists the models the service has' ($Ui.InAiText.Items.Count -eq 2 -and $Ui.JobText.Text -like 'It has 2 models*')
    $Ui.InAiText.Text = 'gemma3:12b'; $Ui.InAiKey.Password = 'topsecret'; Shot 'ai-add'
    'badkey' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnAiSave
    Check 'a refused key keeps the form open and says why' ((Shown $Ui.AiForm) -and $Ui.JobText.Text -like '*it refused the key. Tick "Save it even*' -and $Ui.InAiKey.Password); Shot 'ai-refused'
    '' | Set-Content "$tmp\mode.txt"; $Ui.CkAiAnyway.IsChecked = $true; Press $Ui.BtnAiSave
    $c = Calls | Where-Object { $_.args[0] -eq 'ai' -and $_.args[1] -eq 'add' } | Select-Object -Last 1
    Check 'the key is not on the command line' ($c.LARIS_VALUE -eq 'topsecret' -and ($c.args -join ' ') -notlike '*topsecret*' -and ($c.args -join ' ') -like '*anyway*' -and -not $Ui.InAiKey.Password -and -not (Shown $Ui.AiForm))
    $Ui.AiList.SelectedIndex = 0; Press $Ui.BtnAiChange
    Check 'what LARIS chooses for LARIS Cloud cannot be changed' (-not $Ui.InAiUrl.IsEnabled -and -not $Ui.InAiText.IsEnabled -and $Ui.InAiLimit.IsEnabled)
    $Ui.InAiLimit.Text = ''; Press $Ui.BtnAiSave
    Check 'but its limit can' (((Calls | Where-Object { $_.args[0] -eq 'ai' -and $_.args[1] -eq 'change' } | Select-Object -Last 1).args -join ' ') -match '^ai change LARIS Cloud --?limit 0 --?warn 0400')
    $Ui.AiList.SelectedIndex = 1; Press $Ui.BtnAiRemove
    Check 'removing one asks first' ($Said[-1] -like 'Take Office AI out of the list?*key is deleted*')
    if (-not $TestDocker) {
        Go 'Control'; Wait-Idle; Shot 'control'
        Check 'AI control shows the tools, what they did, and what waits for a yes' ($Ui.ControlList.Items.Count -eq 2 -and (Shown $Ui.WaitBox) -and $Ui.CkControl.IsChecked -and $Ui.ControlLog.Text -like '*Claude  Back up now  done*' -and (Texts $Ui.WaitList) -contains 'Claude wants to: Restart')
        Press $Ui.WaitList.Children[1].Children[0]
        Check 'a yes is sent for that one question' ((Last 'aitools').args -join ' ' -eq 'aitools --json' -and @(Calls | Where-Object { ($_.args -join ' ') -eq 'aitools yes 4821' }).Count -eq 1)
        Press $Ui.BtnControlAdd
        Check 'a new AI tool starts with looking only' (@($MayBoxes.Keys | Where-Object { $MayBoxes[$_].SelectedItem.Tag -ne 'off' }).Count -eq 9 -and $MayBoxes['restart'].SelectedItem.Tag -eq 'off' -and @($HideBoxes.Values | Where-Object { -not $_.IsChecked }).Count -eq 0)
        $Ui.ControlPreset.SelectedIndex = 2; Shot 'control-add'
        Check 'the heavy things can only be asked for' ($MayBoxes['install_update'].SelectedItem.Tag -eq 'ask' -and $MayBoxes['install_update'].Items.Count -eq 2 -and $MayBoxes['restart'].SelectedItem.Tag -eq 'on')
        $Ui.InControlUntil.Text = 'soon'; Press $Ui.BtnControlSave
        Check 'a day that is none is refused' ($Ui.JobText.Text -like 'Write the day like*' -and (Shown $Ui.ControlForm))
        $Ui.InControlUntil.Text = '2027-01-31'; $Ui.InControlWords.Text = 'Projek Naga; Siti'; Press $Ui.BtnControlSave
        $a = (Calls | Where-Object { $_.args[0] -eq 'aitools' -and $_.args[1] -eq 'add' } | Select-Object -Last 1).args -join ' '
        Check 'it sends what may be done, what is hidden and until when' ($a -like 'aitools add Claude --on status,*restart* --ask stop,repair,install_update,roll_back --hide contacts,names,network,folders --words=Projek Naga; Siti --until 2027-01-31 --per-hour 10')
        Check 'the line for the AI tool is shown once' ((Shown $Ui.ControlKeyBox) -and $ControlLine -like 'claude mcp add laris-server*mcp' -and -not (Shown $Ui.ControlForm)); Shot 'control-key'
        Press $Ui.BtnControlKeyDone
        Check 'and then it is gone' (-not (Shown $Ui.ControlKeyBox) -and -not $Ui.ControlKey.Text -and -not $ControlLine)
        $Ui.ControlList.SelectedIndex = 0; Press $Ui.BtnControlChange
        Check 'changing starts from what it may do now' ($MayBoxes['back_up'].SelectedItem.Tag -eq 'on' -and $MayBoxes['restart'].SelectedItem.Tag -eq 'ask' -and $MayBoxes['stop'].SelectedItem.Tag -eq 'off'); Press $Ui.BtnControlCancel
        Press $Ui.BtnControlRemove
        Check 'removing one asks first, with its key' ($Said[-1] -like 'Remove Claude?*key stops at once*')
    } else { Check 'the Docker edition has no AI control yet' (-not (Shown $Ui.NavControl)) }
    Go 'Usage'; Wait-Idle; Shot 'limits-none'
    Check 'without limits the fields are empty and nobody is told' (-not $Ui.InCores.Text -and $Ui.InAlertAt.Text -eq '90' -and (Texts $Ui.AlertList) -like 'Nobody is told yet*' -and -not (Shown $Ui.BtnAlertTest) -and -not (Shown $Ui.LimitOpen))
    Press $Ui.BtnLimits
    Check 'saving nothing says so' ($Ui.JobText.Text -like 'Nothing was changed*' -and -not (Last 'limits'))
    $Ui.InCores.Text = 'two'; Press $Ui.BtnLimits
    Check 'a word is not a number of cores' ($Ui.JobText.Text -like 'Processor cores: write a number*' -and -not (Last 'limits'))
    $Ui.InCores.Text = '2'; $Ui.InMemory.Text = '4'; Press $Ui.BtnLimits
    Check 'the limits are saved, after a word about the restart' (((Last 'limits').args -join ' ') -match '^limits --?cores 2 --?memory 4' -and $Said[-1] -like 'Save these limits?*starts again*')
    $Ui.AlertKind.SelectedIndex = 3; $Ui.InAlertTo.Text = 'https://hooks.example.com/topsecret'; Press $Ui.BtnAlertAdd
    Check 'the address of a channel is not on the command line' ((Last 'limits').LARIS_VALUE -like '*topsecret' -and ((Last 'limits').args -join ' ') -notlike '*topsecret*' -and ((Last 'limits').args -join ' ') -like 'limits tell hook*' -and -not $Ui.InAlertTo.Text)
    $Ui.AlertKind.SelectedIndex = 1; $Ui.InAlertTo.Text = '+60 12-345 6789'; Press $Ui.BtnAlertAdd
    Check 'a WhatsApp number is cleaned' (((Last 'limits').args -join ' ') -match '^limits tell whatsapp --?number 60123456789')
    $Ui.AlertKind.SelectedIndex = 0
    Check 'Telegram needs no address' (-not (Shown $Ui.InAlertTo) -and $Ui.AlertHint.Text -like '*Link my Telegram*')
    'over' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnUsageAgain
    Check 'what is over a limit is said, with who is told' ((Shown $Ui.LimitOpen) -and $Ui.LimitOpen.Text -like '*1.9 of 2 processor cores*' -and $Ui.InMemory.Text -eq '4' -and $Ui.AlertList.Children.Count -eq 4 -and (Shown $Ui.BtnAlertTest))
    $Ui.LimitNow.BringIntoView(); $Window.UpdateLayout(); Shot 'limits-over'; $Ui.BtnAlertAdd.BringIntoView(); $Window.UpdateLayout(); Shot 'alerts'
    Press $Ui.AlertList.Children[0].Children[0]
    Check 'one of them can be stopped' (((Last 'limits').args -join ' ') -like 'limits tell telegram off*')
    Press $Ui.BtnAlertTest
    Check 'a test can be sent' (((Last 'limits').args -join ' ') -like 'limits test*')
    'nochats' | Set-Content "$tmp\mode.txt"; Go 'Chats'; Wait-Idle; Shot 'chats-none'
    Check 'Telegram and WhatsApp start with their forms' ((Shown $Ui.TgForm) -and (Shown $Ui.WaForm) -and -not (Shown $Ui.TgButtons) -and -not (Shown $Ui.WaButtons) -and -not (Shown $Ui.ChatShopBox))
    Press $Ui.BtnBotFather
    Check 'BotFather is one click away' ($script:Opened -eq 'https://t.me/BotFather')
    'waiting' | Set-Content "$tmp\mode.txt"; $Ui.BtnTgNew.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent)))
    $until = (Get-Date).AddSeconds(20); while ($script:Opened -notlike "*start=own_*" -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 100; Step-Job }
    Check 'the LARIS bot opens, and the window waits' ($script:Opened -ceq 'https://t.me/LarisNiagaBot?start=own_SAMPLE2345' -and (Shown $Ui.TgWait) -and (Shown $Ui.BtnTgAgain) -and $Ui.Pages.IsEnabled); Shot 'chats-new'
    Press $Ui.BtnTgStop
    Check 'waiting for Telegram can be stopped' (-not $Job -and -not (Shown $Ui.TgWait))
    'toolate' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnTgNew
    Check 'a link that is over says so' ($Ui.JobText.Text -like 'That link is no longer good*' -and -not (Shown $Ui.TgWait))
    'threebots' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnTgNew; Wait-Idle; Shot 'chats-three'
    Check 'several bots: how many, and which one' ($Ui.TgText.Text -like '3 of 10 bots connected*' -and $Ui.JobText.Text -like 'Done: your new bot*' -and (Shown $Ui.TgPickBox) -and $Ui.TgPick.Items.Count -eq 3 -and (Shown $Ui.BtnTgToken) -and -not (Shown $Ui.TgForm))
    $Ui.TgPick.SelectedIndex = 1; Press $Ui.BtnTgOpen
    Check 'the chosen bot opens' ($script:Opened -eq 'https://t.me/kedai_ali_klang_bot')
    Press $Ui.BtnTgToken; Check 'a token goes in beside them' ((Shown $Ui.TgForm) -and -not (Shown $Ui.BtnTgToken))
    'nochats' | Set-Content "$tmp\mode.txt"; Go 'Home'; Wait-Idle; Go 'Chats'; Wait-Idle
    $Ui.InTgToken.Password = 'hello'; Press $Ui.BtnTgConnect
    Check 'half a token is refused here' ($Ui.JobText.Text -like 'That is not a whole bot token*' -and -not (Last 'chats').LARIS_VALUE)
    $bot = '12345678:' + 'a' * 35; $Ui.InTgToken.Password = $bot
    'badbot' | Set-Content "$tmp\mode.txt"; $j = $Ui.BtnTgConnect; Press $j
    Check 'a token Telegram refuses stays in the form' ($Ui.JobText.Text -like '*does not accept that token*' -and $Ui.InTgToken.Password -eq $bot)
    'nochats' | Set-Content "$tmp\mode.txt"; Go 'Home'; Wait-Idle; Go 'Chats'; Wait-Idle
    $Ui.InWaNumber.Text = '+60 12'; Press $Ui.BtnWaConnect
    Check 'the phone number itself is not its ID' ($Ui.JobText.Text -like 'The phone number ID has digits only*')
    $Ui.InWaNumber.Text = '109876543210'; $Ui.InWaToken.Password = 'topsecret1'; $Ui.InWaSecret.Password = 'topsecret2'
    '' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnWaConnect
    $c = Calls | Where-Object { $_.args[0] -eq 'chats' -and $_.args[1] -eq 'whatsapp' } | Select-Object -Last 1
    Check 'both secrets go through the environment' ($c.LARIS_VALUE -eq 'topsecret1' -and $c.LARIS_VALUE2 -eq 'topsecret2' -and ($c.args -join ' ') -like '*109876543210*' -and ($c.args -join ' ') -notlike '*topsecret*' -and -not $Ui.InWaToken.Password)
    Check 'connected without a web address: it says what works' ($Ui.TgText.Text -like 'Connected: @kedai_ali_bot*' -and $Ui.WaText.Text -like '*can send, but messages cannot come in yet*' -and (Shown $Ui.BtnWaAddress) -and -not (Shown $Ui.WaHook)); Shot 'chats-connected'
    Press $Ui.BtnTgOpen
    Check 'the bot opens' ($script:Opened -eq 'https://t.me/kedai_ali_bot')
    Press $Ui.BtnWaAddress
    Check 'the web address is one click away' ($Page -eq 'Settings')
    'chathook' | Set-Content "$tmp\mode.txt"; Go 'Chats'; Wait-Idle; Press $Ui.BtnWaLook
    Check 'with an address it gives what Meta wants' ((Shown $Ui.WaHook) -and $Ui.WaCallback.Text -like 'https://*/webhooks/whatsapp/b/sample' -and $Ui.WaVerify.Text -eq 'sample-verify' -and $Ui.TgText.Text -like '*does not work*' -and (Shown $Ui.TgForm) -and (Shown $Ui.ChatShopBox)); Shot 'chats-hook'
    Press $Ui.BtnTgOff; Press $Ui.BtnWaOff
    $a = Calls | Where-Object { $_.args[0] -eq 'chats' -and $_.args[2] -eq 'off' } | ForEach-Object { $_.args -join ' ' }
    Check 'disconnecting asks first and names the business' ($Said[-1] -like 'Disconnect WhatsApp?*' -and @($a).Count -eq 2 -and $a[0] -like 'chats telegram off *ot kedai_ali_bot *usiness SAMPLE Kedai Ali*')
    $Ui.ChatShop.SelectedIndex = 1
    Check 'another business shows its own' ((Shown $Ui.TgForm) -and (Shown $Ui.WaForm) -and -not (Shown $Ui.WaHook))
    '' | Set-Content "$tmp\mode.txt"; Go 'Settings'; Wait-Idle
    $Ui.InSetName.Text = 'mailtrap_api_token'; $Ui.InSetValue.Text = 'a b"c'; Press $Ui.BtnSet
    Check 'a setting is saved through the environment' (((Last 'config').args -join ' ') -like 'config set MAILTRAP_API_TOKEN*' -and (Last 'config').LARIS_VALUE -eq 'a b"c')
    $Ui.InSetName.Text = 'SECRET_KEY'; Press $Ui.BtnUnset
    Check 'a setting LARIS cannot live without is not removed' (((Last 'config').args -join ' ') -notlike 'config unset SECRET_KEY*')
    $Ui.SetDomain.Text = ''; Press $Ui.BtnDomain
    Check 'an empty address means this computer only' (((Last 'domain').args -join ' ') -like 'domain none*')
    $Ui.InAnywhere.Text = 'Kedai Ali'; Press $Ui.BtnAnywhere
    Check 'a name with a space is no address' (-not (Last 'anywhere') -and $Ui.JobText.Text -like 'Use 3 to 40*')
    $Ui.InAnywhere.Text = 'Kedai-Ali'; Press $Ui.BtnAnywhere
    Check 'opening the way in asks first' ($Said[-1] -like 'Let people open this server from anywhere*' -and ((Last 'anywhere').args -join ' ') -like 'anywhere kedai-ali*')
    Check 'without a home page there is nothing to open or turn off' ((Shown $Ui.BtnSiteOn) -and -not (Shown $Ui.BtnSiteOff) -and -not (Shown $Ui.BtnSitePhp))
    Go 'Settings'; $Ui.BtnSiteOn.BringIntoView(); Shot 'home-page'
    Press $Ui.BtnSiteOn
    Check 'turning on a home page asks first' ($Said[-1] -like 'Open LARIS with a home page*' -and ((Last 'site').args -join ' ') -like 'site on*')
    if (-not $TestDocker) {
        Go 'Updates'
        Check 'no newer version: nothing to install' (-not (Shown $Ui.BtnNetInstall) -and $Ui.NetText.Text -like 'You run 2026*no newer version.')
        'online' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnNetCheck; Shot 'update-online'
        Check 'a newer version on our site is offered' (((Last 'update').args -join ' ') -eq 'update --check' -and (Shown $Ui.BtnNetInstall) -and $Ui.NetText.Text -like 'Version 2026.0.12 is out*')
        Press $Ui.BtnNetInstall
        Check 'installing it asks first' ($Said[-1] -like 'Download and install version 2026.0.12?*' -and ((Last 'update').args -join ' ') -like 'update *LARIS-Enterprise-2026.0.12.exe')
        Check 'it downloads first, then the updater installs and opens LARIS again' (@(Calls | Where-Object { ($_.args -join ' ') -eq 'update --download' }).Count -eq 1 -and $Relaunched[-1][0] -like 'LARIS Enterprise is now 2026.0.12.*')
        'updatefails' | Set-Content "$tmp\mode.txt"; Start-Updater '2026.0.12' @('update', 'x.exe') @('Checking the signature', 'Unpacking version 2026.0.12', 'Backing up', 'Starting version 2026.0.12'); Wait-Idle; Shot 'updater-failed'
        Check 'an update that fails says why, and leads back' (-not (Shown $Ui.RailPanel) -and (Shown $Ui.WorkError) -and $Ui.WorkError.Text -like '*did not start*' -and (Shown $Ui.BtnWorkBack))
        'online' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnWorkBack
        Check 'back in the full window' ((Shown $Ui.RailPanel) -and $Window.Title -like 'LARIS Enterprise*')
        $was = $Relaunched.Count; 'otherversion' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnRefresh
        Check 'a version that changed meanwhile opens the window again, but not for ever' ($Relaunched.Count -gt $was -and $Relaunched.Count -le $was + 3 -and $Relaunched[-1][0] -like 'LARIS is now 2026.0.12.ALPHA*')
        'ahead' | Set-Content "$tmp\mode.txt"; Press $Ui.BtnRefresh; Go 'Settings'; $Ui.CardChannel.IsExpanded = $true; $Window.UpdateLayout(); $Ui.CardOther.BringIntoView(); Shot 'channel'
        Check 'a server that is ahead of the release can stay or go back' ((Shown $Ui.BackBox) -and $Ui.BackText.Text -like '*newest release is 2026.0.10.ALPHA*' -and $Ui.RbRelease.IsChecked)
        Press $Ui.BtnBackNow
        Check 'going back asks, copies the data and says what stays behind' ($Said[-1] -like 'Go back to the release 2026.0.10.ALPHA now?*' -and ((Last 'channel').args -join ' ') -eq 'channel release --now' -and $Relaunched[-1][1] -like 'Your data was copied*')
        Go 'Settings'; $Ui.RbNightly.IsChecked = $true; Press $Ui.BtnChannel
        Check 'Nightly asks first' ($Said[-1] -like 'Get new versions first?*' -and ((Last 'channel').args -join ' ') -eq 'channel nightly')
        'online' | Set-Content "$tmp\mode.txt"; Go 'Updates'
        $Ui.CkAuto.IsChecked = $true; Press $Ui.CkAuto
        Check 'installing by itself can be turned on' (((Last 'update').args -join ' ') -eq 'update --auto 02:00')
        $Ui.InAutoAt.Text = '29:00'; $Ui.CkAuto.IsChecked = $true; Press $Ui.CkAuto
        Check 'a time that does not exist is not sent' ($Ui.JobText.Text -like 'Use a time from 00:00*' -and ((Last 'update').args -join ' ') -eq 'update --auto 02:00')
        Check 'it says which clock is meant' ($Ui.ClockText.Text -like 'By the clock of this computer*')
        '' | Set-Content "$tmp\mode.txt"
    } else { Check 'the Docker edition updates from a file' (-not (Shown $Ui.NetBox)) }
    Press $Ui.BtnRollback; if ($TestDocker) { Press $Ui.BtnSecurity }; Press $Ui.BtnStop; Press $Ui.BtnRestart; Press $Ui.BtnBackup; Press $Ui.BtnLogs; Press $Ui.BtnPeople
    Go 'Settings'; $Ui.InDevice.Text = 'my phone'; Press $Ui.BtnDeviceYes
    Check 'a device is approved by its code, not its name' ($Ui.JobText.Text -like 'Enter the code in front*' -and -not (Last 'devices'))
    Press $Ui.BtnDevices; $Ui.InDevice.Text = ' 3FA9C1D2 '; $Ui.InDevice.BringIntoView(); $Window.UpdateLayout(); Shot 'devices'; Press $Ui.BtnDeviceYes
    Check 'the approved device goes to the tool' (((Last 'devices').args -join ' ') -like 'devices approve 3fa9c1d2*' -and -not $Ui.InDevice.Text)
    Press $Ui.BtnDevicesOff
    Check 'letting any device in asks first' (((Last 'devices').args -join ' ') -like 'devices off*' -and $Said[-1] -like 'Let any device sign in again?*')
    Check 'every other button runs its command' (@(@('rollback', 'stop', 'restart', 'backup', 'logs', 'reset-owner') + @(if ($TestDocker) { 'security' }) | Where-Object { -not (Last $_) }).Count -eq 0)
    if (-not $TestDocker) {
        $was = [IO.File]::ReadAllText("$tmp\ai_control.json"); [IO.File]::WriteAllText("$tmp\ai_control.json", ($was -replace '"on": ?true', '"on": false'))
        Go 'Control'; Press $Ui.BtnRefresh; Wait-Idle; Go 'Home'; Wait-Idle; Go 'Control'; Wait-Idle; Shot 'control-off'
        Check 'AI control that is off says so' (Shown $Ui.ControlOffBox)
        Press $Ui.BtnControlOn
        Check 'and one button turns it on' (((Calls | Where-Object { $_.args[0] -eq 'aitools' -and $_.args[1] -notlike '-*json' } | Select-Object -Last 1).args -join ' ') -eq 'aitools on')
        [IO.File]::WriteAllText("$tmp\ai_control.json", $was); Go 'Home'; Wait-Idle; Go 'Control'; Wait-Idle
        Check 'the notice goes away' (-not (Shown $Ui.ControlOffBox))
    }
    Go 'Home'; Wait-Idle; Go 'Usage'; Shot 'spinner'
    Check 'a circle turns while it measures, and stops when it is done' ((Shown $Ui.UsageTextSpin) -and $Ui.UsageText.Text -like 'Measuring*...')
    Wait-Idle; Check 'nothing turns when nothing goes on' (-not @($Ui.Keys | Where-Object { $_ -like '*Spin' -and (Shown $Ui[$_]) }).Count)
    # the console
    Go 'Console'
    Check 'the console has what the buttons did' ($Ui.ConsoleBox.Text -like "*  $Tool backup*" -and $Ui.ConsoleBox.Text -like '*an old line*')
    $Ui.InCommand.Text = 'laris.cmd config set SMTP_PASSWORD "very secret"'; Press $Ui.BtnRun
    Check 'a typed command runs; its value is not on the screen or the command line' (((Last 'config').args -join ' ') -like 'config set SMTP_PASSWORD*' -and (Last 'config').LARIS_VALUE -ceq 'very secret' -and ((Last 'config').args -join ' ') -notlike '*secret"*' -and $Ui.ConsoleBox.Text -notlike '*very secret*' -and $Typed[-1] -notlike '*very*')
    $Ui.InCommand.Text = 'doctor'; Press $Ui.BtnRun; Shot 'console'
    Check 'and says what it said' ($Ui.ConsoleBox.Text -like '*There is no database backup*' -and -not (Shown $Ui.JobPanel) -and -not $Ui.InCommand.Text)
    Step-Typed -1; Step-Typed -1
    Check 'the up arrow brings back what was typed' ($Ui.InCommand.Text -eq 'config set SMTP_PASSWORD')
    $before = @(Calls).Count; $Ui.InCommand.Text = 'serve'; Press $Ui.BtnRun
    Check 'what LARIS runs for itself is refused' (@(Calls).Count -eq $before)
    $Ui.InCommand.Text = 'logs app --follow'; Press $Ui.BtnRun
    $end = (Get-Date).AddSeconds(20); while ($Ui.LiveBox.Text -notlike '*one more, pid*' -and (Get-Date) -lt $end) { Step-Live; Start-Sleep -Milliseconds 50 }
    Shot 'console-live'
    Check 'the server log runs live' ((Shown $Ui.LiveBox) -and -not (Shown $Ui.ConsoleBox) -and $Ui.LiveBox.Text -match 'one more, pid (\d+)')
    $all = $Ui.LiveBox.Text
    $Ui.CkAll.IsChecked = $false; Update-Levels; Shot 'console-errors'
    Check 'only warnings and errors, with the lines that belong to them' ($Ui.LiveBox.Text -like '*it broke*x.py*' -and $Ui.LiveBox.Text -notlike '*GET /ready*' -and $Ui.LevelText.Text -match '^\d+ of \d+ lines$')
    $Ui.CkError.IsChecked = $false; $Ui.CkInfo.IsChecked = $true; Update-Levels
    Check 'several levels can be chosen' ($Ui.LiveBox.Text -like '*GET /ready*' -and $Ui.LiveBox.Text -notlike '*it broke*')
    $Ui.CkAll.IsChecked = $true; Update-Levels
    Check 'Everything brings the full log back' ($Ui.LiveBox.Text -eq $all)
    $logger = [int]($Ui.LiveBox.Text -replace '(?s).*pid (\d+).*', '$1')
    Go 'Remove'; Start-Sleep -Milliseconds 300
    Check 'and stops when you leave the page' (-not $Live -and -not (Get-Process -Id $logger -ErrorAction SilentlyContinue))
    $Ui.RbCommands.IsChecked = $true
    Check 'Remove stays off until the word is typed' (-not $Ui.BtnRemove.IsEnabled)
    $Ui.InWord.Text = 'uninstall'; Check 'and then turns on' $Ui.BtnRemove.IsEnabled
    Press $Ui.BtnRemove
    Check 'removing keeps the data by default' ((Last 'uninstall').args -contains $(if ($TestDocker) { '-KeepData' } else { '--keep-data' }) -and (Last 'uninstall').args -contains $(if ($TestDocker) { '-ConfirmWord' } else { '--confirm' }))
    # every box has a name a screen reader can say, and every button does something
    Go 'Settings'; Shot 'settings-start'
    Check 'Settings says when LARIS starts' ($(if ($TestDocker) { -not (Shown $Ui.StartBox) -and $Ui.StartText.Text -like '*Docker Desktop*' } else { $Ui.RbStartSignin.IsChecked }))
    if (-not $TestDocker) { $Ui.RbStartOff.IsChecked = $true; Press $Ui.BtnStartup; Check 'and changes it' (((Last 'startup').args -join ' ') -eq 'startup off') }
    $Ui.CkPathNow.IsChecked = $true; Press $Ui.CkPathNow
    Check 'the laris command can be turned on' (((Last 'path').args -join ' ') -like 'path on*' -and (Last 'install').args -contains $(if ($TestDocker) { '-AddPath' } else { '--add-path' }))
    Press $Ui.BtnRepair
    Check 'repairing asks first, then runs' ($Said[-1] -like 'Repair LARIS now?*' -and (Last 'repair') -and (Shown $Ui.BtnRepairFile) -eq (-not $TestDocker))
    $noLabel = $Ui.Keys | Where-Object { ($Ui[$_] -is [Windows.Controls.TextBox] -or $Ui[$_] -is [Windows.Controls.PasswordBox]) -and -not [Windows.Automation.AutomationProperties]::GetName($Ui[$_]) }
    Check "every box has a label $noLabel" (-not $noLabel)
    $src = [IO.File]::ReadAllText("$tmp\versions\2026.0.11.ALPHA\enterprise\windows\laris-gui.ps1")
    $dead = $Ui.Keys | Where-Object { $Ui[$_] -is [Windows.Controls.Button] -and $src -notlike "*`$Ui.$_.Add_Click(*" }
    Check "every button does something $dead" (-not $dead)
} finally {
    $Window.Close(); Set-Location $env:TEMP; Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
"$(if ($bad) { "$bad WRONG" } else { 'all good' })"
exit $bad
