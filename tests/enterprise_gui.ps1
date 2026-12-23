# Drives the LARIS Enterprise window (enterprise/windows/laris-gui.ps1) with a stand-in for laris.ps1, and checks what it shows and what it runs.
#   powershell -NoProfile -ExecutionPolicy Bypass -STA -File tests\enterprise_gui.ps1 [-Shots folder]    -Shots also saves a picture of every page
param([string]$Shots = '')
$ErrorActionPreference = 'Stop'
$tmp = Join-Path ([IO.Path]::GetTempPath()) "laris gui $([guid]::NewGuid().ToString('N').Substring(0,8))"  # with a space, as in a real install
New-Item -ItemType Directory "$tmp\enterprise", "$tmp\backups" | Out-Null
Copy-Item "$PSScriptRoot\..\enterprise\windows" "$tmp\enterprise" -Recurse
[IO.File]::WriteAllText("$tmp\VERSION", '2.0.0')
# the stand-in records its arguments and the environment it was given, then answers like the real tool
[IO.File]::WriteAllText("$tmp\fake.ps1", @'
$e = [ordered]@{ args = $args }
foreach ($k in 'LARIS_BUSINESS','LARIS_OWNER_NAME','LARIS_OWNER_PASSWORD','LARIS_VALUE','LARIS_NEW_PASSWORD','OFFSITE_SECRET') { $e[$k] = [Environment]::GetEnvironmentVariable($k) }
[IO.File]::AppendAllText("$PSScriptRoot\calls.txt", (ConvertTo-Json -Compress $e) + "`n")
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
$mode = if (Test-Path "$PSScriptRoot\mode.txt") { Get-Content "$PSScriptRoot\mode.txt" } else { '' }
switch ($args[0]) {
  'check' { if ($mode -eq 'nodocker') { '[{"level":"FAIL","name":"Docker","message":"Docker Desktop is not installed.","fix":"Install it.","action":"get-docker"}]' } else { '[{"level":"PASS","name":"Docker","message":"Docker is running.","fix":"","action":""},{"level":"WARN","name":"Memory","message":"Docker may use only 1.2 GB of memory.","fix":"LARIS will be slow.","action":""}]' } }
  'status' { '{"version":"2.0.0","installed":true,"finished":true,"docker":true,"url":"https://laris.example.com","services":["db","app","backup"],"ready":true,"previous":"1.9.0"}' }
  'install' { '== 1/5 Checking this computer'; '== 3/5 Building LARIS'; if ($mode -eq 'fail') { 'ERROR: The build failed.'; exit 1 }; [IO.File]::WriteAllText("$PSScriptRoot\.installed", '2.0.0') }
  'doctor' { '[PASS] Docker: Docker is running.'; '[FAIL] backups: There is no database backup from the last 36 hours.'; '       fix: laris.ps1 logs backup'; exit 1 }
}
exit 0
'@)
$env:LARIS_PS_SOURCE_ONLY = '1'; $env:LARIS_ENGINE = "$tmp\fake.ps1"
. "$tmp\enterprise\windows\laris-gui.ps1"
$script:Said = @()
function Ask-YesNo([string]$t) { $script:Said += $t; $true }  # no message boxes in a test
function Open-Laris([string]$url) { $script:Opened = $url }
$bad = 0
function Check([string]$what, [bool]$good) { if ($good) { "ok    $what" } else { $script:bad++; "WRONG $what" } }
function Wait-Idle { $end = (Get-Date).AddSeconds(30); while ($Job) { if ((Get-Date) -gt $end) { throw "stuck in: $($Job.Title)" }; $f = New-Object Windows.Threading.DispatcherFrame; [void]$Window.Dispatcher.BeginInvoke([Windows.Threading.DispatcherPriority]::Background, [Action] { $f.Continue = $false }.GetNewClosure()); [Windows.Threading.Dispatcher]::PushFrame($f); Start-Sleep -Milliseconds 30 } }
function Press($b) { $b.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Primitives.ButtonBase]::ClickEvent))); Wait-Idle }
function Calls { @([IO.File]::ReadAllLines("$tmp\calls.txt") | ForEach-Object { $_ | ConvertFrom-Json }) }
function Last([string]$cmd) { Calls | Where-Object { $_.args[0] -eq $cmd } | Select-Object -Last 1 }
function Shown($e) { $e.Visibility -eq 'Visible' }
function Texts($p) { foreach ($c in $p.Children) { if ($c -is [Windows.Controls.TextBlock]) { $c.Text } elseif ($c.Children) { Texts $c } } }
$n = 0
function Shot([string]$name) {
    if (-not $Shots) { return }
    New-Item -ItemType Directory -Force $Shots | Out-Null
    $Window.UpdateLayout(); $w = $Window.Content
    $r = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]$w.ActualWidth), ([int]$w.ActualHeight), 96, 96, ([Windows.Media.PixelFormats]::Pbgra32)
    $v = New-Object Windows.Media.DrawingVisual; $c = $v.RenderOpen(); $rect = New-Object Windows.Rect 0, 0, $w.ActualWidth, $w.ActualHeight
    $c.DrawRectangle([Windows.Media.Brushes]::White, $null, $rect); $c.DrawRectangle((New-Object Windows.Media.VisualBrush $w), $null, $rect); $c.Close(); $r.Render($v)
    $e = New-Object Windows.Media.Imaging.PngBitmapEncoder; $e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($r))
    $script:n++; $f = [IO.File]::Create((Join-Path (Resolve-Path $Shots) ('{0:00}-{1}.png' -f $n, $name))); $e.Save($f); $f.Close()
}
try {
    if ($Shots) { $Window.WindowStartupLocation = 'Manual'; $Window.Left = -3000; $Window.ShowInTaskbar = $false; $Window.ShowActivated = $false; $Window.Show() }

    # the wizard
    'nodocker' | Set-Content "$tmp\mode.txt"
    Start-Window; Wait-Idle; Shot 'check-no-docker'
    Check 'no Docker: Next is off and the download is offered' (-not $Ui.BtnNext.IsEnabled -and (Shown $Ui.BtnGetDocker))
    '' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnRecheck; Shot 'check-ok'
    Check 'a warning does not block' ($Ui.BtnNext.IsEnabled -and -not (Shown $Ui.BtnGetDocker))
    Press $Ui.BtnNext; Press $Ui.BtnNext; Shot 'licence-error'
    Check 'an empty key is refused' ($Page -eq 'Licence' -and (Shown $Ui.FormError))
    $Ui.InKey.Text = " MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY= "; $Ui.InEmail.Text = 'nobody'
    Press $Ui.BtnNext
    Check 'a bad email is refused' ($Page -eq 'Licence')
    $Ui.InEmail.Text = 'owner@example.com'; Press $Ui.BtnNext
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
    Check 'a failed install says why and offers to try again' ($Page -eq 'Work' -and $Ui.WorkError.Text -like 'The build failed.*' -and $Ui.BtnNext.Content -eq '_Try again')
    '' | Set-Content "$tmp\mode.txt"
    Press $Ui.BtnNext; Shot 'done'
    $c = Last 'install'
    Check 'install succeeds the second time' ($Page -eq 'Done')
    Check 'names arrive unharmed' ($c.LARIS_BUSINESS -ceq $shop -and $c.LARIS_OWNER_NAME -ceq "Aminah O'Neil")
    Check 'the address and key are passed on' (($c.args -join ' ') -like '*-PublicKey MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY= -Domain laris.example.com*')
    Check 'the password is strong, shown, and not on the command line' ($Ui.OutPassword.Text -cmatch '^([a-z2-9]{5}-){3}[a-z2-9]{5}$' -and $c.LARIS_OWNER_PASSWORD -ceq $Ui.OutPassword.Text -and ($c.args -join ' ') -notlike "*$($Ui.OutPassword.Text)*")
    Check 'the password is not in the details' ($Ui.LogBox.Text -notlike "*$($Ui.OutPassword.Text)*")

    # the control panel
    [IO.File]::WriteAllText("$tmp\backups\laris-20261223-010203.sql.gz", 'x' * 3000)
    [IO.File]::WriteAllText("$tmp\.env", "A='1'`n")
    Press $Ui.BtnNext
    Check 'Open LARIS opens the address and moves on' ($script:Opened -eq 'https://laris.example.com' -and $Page -eq 'Home' -and -not $Ui.OutPassword.Text)
    Shot 'home'
    Check 'running: Open and Stop, no Start' ((Shown $Ui.BtnOpen) -and -not (Shown $Ui.BtnStart) -and $Ui.BtnStop.IsEnabled)
    $i = 0
    foreach ($p in 'Home', 'Health', 'Updates', 'Backups', 'Settings', 'Remove') { $Ui.NavList.SelectedIndex = $i++; Check "the $p page opens" ($Page -eq $p -and (Shown $Ui["Page$p"])); if ($p -ne 'Home' -and $p -ne 'Health') { Shot $p.ToLower() } }
    $Ui.NavList.SelectedIndex = 1; Press $Ui.BtnDoctor; Shot 'health'
    Check 'problems are listed with their fix' ((Texts $Ui.HealthList) -contains 'Health check, Show recent log' -and (Texts $Ui.HealthList) -contains 'Fix')
    $Ui.NavList.SelectedIndex = 3
    Check 'backups are listed' ($Ui.DumpList.Items.Count -eq 1 -and -not $Ui.BtnRestore.IsEnabled)
    $Ui.DumpList.SelectedIndex = 0; Press $Ui.BtnRestore
    Check 'restore asks first and passes a path with spaces' ($Said[-1] -like 'Put this backup back?*' -and (Last 'restore').args[1] -eq "$tmp\backups\laris-20261223-010203.sql.gz")
    Press $Ui.BtnOffsite
    Check 'an empty storage form is refused' (-not (Last 'offsite') -and $Ui.JobText.Text -like 'Fill in*')
    $Ui.InEndpoint.Text = 'https://s3.example.com'; $Ui.InBucket.Text = 'b'; $Ui.InAccess.Text = 'id'; $Ui.InSecret.Password = 'topsecret'; Press $Ui.BtnOffsite
    Check 'the storage secret is not on the command line' ((Last 'offsite').OFFSITE_SECRET -eq 'topsecret' -and ((Last 'offsite').args -join ' ') -notlike '*topsecret*' -and -not $Ui.InSecret.Password)
    $Ui.InSetName.Text = 'mailtrap_api_token'; $Ui.InSetValue.Text = 'a b"c'; Press $Ui.BtnSet
    Check 'a setting is saved through the environment' (((Last 'config').args -join ' ') -eq 'config set MAILTRAP_API_TOKEN' -and (Last 'config').LARIS_VALUE -eq 'a b"c')
    $Ui.InSetName.Text = 'SECRET_KEY'; Press $Ui.BtnUnset
    Check 'a setting LARIS cannot live without is not removed' (((Last 'config').args -join ' ') -ne 'config unset SECRET_KEY')
    $Ui.SetDomain.Text = ''; Press $Ui.BtnDomain
    Check 'an empty address means this computer only' (((Last 'domain').args -join ' ') -eq 'domain none')
    Press $Ui.BtnRollback; Press $Ui.BtnSecurity; Press $Ui.BtnStop; Press $Ui.BtnRestart; Press $Ui.BtnBackup; Press $Ui.BtnAiCloud; Press $Ui.BtnLogs; Press $Ui.BtnPeople
    Check 'every other button runs its command' (@('rollback', 'security', 'stop', 'restart', 'backup', 'ai', 'logs', 'reset-owner' | Where-Object { -not (Last $_) }).Count -eq 0)
    Check 'Remove stays off until the word is typed' (-not $Ui.BtnRemove.IsEnabled)
    $Ui.InWord.Text = 'uninstall'; Check 'and then turns on' $Ui.BtnRemove.IsEnabled
    Press $Ui.BtnRemove
    Check 'removing keeps the data by default' ((Last 'uninstall').args -contains '-KeepData')
    # every box has a name a screen reader can say, and every button does something
    $noLabel = $Ui.Keys | Where-Object { ($Ui[$_] -is [Windows.Controls.TextBox] -or $Ui[$_] -is [Windows.Controls.PasswordBox]) -and -not [Windows.Automation.AutomationProperties]::GetName($Ui[$_]) }
    Check "every box has a label $noLabel" (-not $noLabel)
    $src = [IO.File]::ReadAllText("$tmp\enterprise\windows\laris-gui.ps1")
    $dead = $Ui.Keys | Where-Object { $Ui[$_] -is [Windows.Controls.Button] -and $src -notlike "*`$Ui.$_.Add_Click(*" }
    Check "every button does something $dead" (-not $dead)
} finally {
    $Window.Close(); Set-Location $env:TEMP; Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
"$(if ($bad) { "$bad WRONG" } else { 'all good' })"
exit $bad
