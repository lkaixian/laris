# The window for LARIS Enterprise on Windows: a setup wizard on a new computer, a control panel once LARIS is installed (docs/ENTERPRISE.md).
# One window for both editions. It does nothing itself: every action runs ..\win.py (nothing else needed) or ..\laris.ps1 (Docker), and it shows what that says. Windows PowerShell 5.1 (WPF). Keep this file plain ASCII.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms
$script:Code = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)  # versions\2026.0.0.ALPHA, or the LARIS folder of the Docker edition
$script:Docker = -not (Test-Path (Join-Path $Code 'runtime\python.exe'))
$script:Root = if ($env:LARIS_HOME) { $env:LARIS_HOME } elseif ($Docker) { $Code } else { Split-Path -Parent (Split-Path -Parent $Code) }  # settings, data and backups
$script:Ui = @{}
$script:Job = $null
$script:Page = ''
$script:Status = $null
$script:Steps = @(@('Check', 'This computer'), @('Licence', 'Sign in'), @('Business', 'Your business'), @('Address', 'Web address'), @('Review', 'Ready to install'), @('Work', 'Installing'), @('Done', 'Finished'))
$script:Password = ''
$script:UpdateOffered = $false
$script:Updating = $false
$script:StepAt = -1
$script:Mine = if (Test-Path (Join-Path $Code 'VERSION')) { ([IO.File]::ReadAllLines((Join-Path $Code 'VERSION')))[0].Trim() } else { '' }  # the version this window belongs to

[xml]$xaml = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'laris-gui.xaml'))
$script:Window = [Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $xaml))
foreach ($n in $xaml.SelectNodes('//*[@*[local-name()="Name" and namespace-uri()="http://schemas.microsoft.com/winfx/2006/xaml"]]')) {
    $name = $n.GetAttribute('Name', 'http://schemas.microsoft.com/winfx/2006/xaml')
    $Ui[$name] = $Window.FindName($name)
}
foreach ($n in $xaml.SelectNodes('//*[local-name()="Label"]')) {  # a screen reader says the label when its box gets the focus
    if ($n.Target -match 'ElementName=(\w+)') { [Windows.Automation.AutomationProperties]::SetName($Ui[$Matches[1]], ($n.Content -replace '_', '')) }
}
function Set-Icon([string]$file) { $Window.Icon = [Windows.Media.Imaging.BitmapFrame]::Create([Uri](Join-Path $PSScriptRoot $file)) }
Set-Icon 'laris.ico'

function Set-AppId([string]$id) {  # before the window exists. Without a name of its own the taskbar takes it for PowerShell, icon included
    if (-not ('Laris.Shell' -as [type])) { Add-Type -Namespace Laris -Name Shell -MemberDefinition '[DllImport("shell32.dll", CharSet = CharSet.Unicode)] public static extern int SetCurrentProcessExplicitAppUserModelID(string id);' }
    [Laris.Shell]::SetCurrentProcessExplicitAppUserModelID($id)
}

function Show-If($el, [bool]$on) { $el.Visibility = if ($on) { 'Visible' } else { 'Collapsed' } }
function New-Text([string]$t, [string]$color = '#1B2B25', [bool]$bold = $false) {
    $b = New-Object Windows.Controls.TextBlock
    $b.Text = $t; $b.TextWrapping = 'Wrap'; $b.Foreground = $color
    if ($bold) { $b.FontWeight = 'SemiBold' }
    $b
}
function Ask-YesNo([string]$t) { [Windows.MessageBox]::Show($Window, $t, 'LARIS Enterprise', 'YesNo', 'Warning', 'No') -eq 'Yes' }

function ConvertTo-WindowWords([string]$t) {  # the tool names its own commands: say where the same thing is in this window
    foreach ($r in @(
            @('config set ([A-Z_]+)( <[^>]+>| \S+)?', 'Settings, Settings by name, $1'), @('domain [^\s,)]+', 'Settings, Web address'), @('anywhere [^\s,)]+', 'Settings, Reach it from anywhere'), @('site( [a-z]+)*', 'Settings, Your own home page'), @('channel( [a-z]+)?', 'Settings, Update channel'), @('logs( [a-z]+)?', 'Health check, Show recent log'),
            @('aitools( [a-z]+)*', 'AI control'), @('chats( [a-z]+)*', 'Telegram, WhatsApp'), @('devices( [a-z]+)*', 'Settings, Approved devices'), @('limits( tell [a-z]+)?', 'Usage and limits'), @('restart', 'Overview, Restart'), @('start', 'Overview, Start'), @('status', 'Overview'), @('doctor', 'Health check, Check now'), @('security', 'Updates, Install security update'), @('repair', 'Repair and Uninstall, Repair LARIS'), @('rollback', 'Updates, Rollback to Previous Version'))) {
        $t = $t -creplace "laris\.(?:cmd|ps1|sh) $($r[0])", $r[1]
    }
    $t
}

# ---------------------------------------------------------------- running the tool without freezing the window
function ConvertTo-PsArgs([string[]]$a) {  # the same words for laris.ps1: --owner-user x becomes -OwnerUser x
    foreach ($x in $a) { if ($x -eq '--follow') { } elseif ($x -eq '--confirm') { '-ConfirmWord' } elseif ($x -match '^--[a-z]') { '-' + ((($x.Substring(2) -split '-') | ForEach-Object { $_.Substring(0, 1).ToUpper() + $_.Substring(1) }) -join '') } else { $x } }
    if ($a[0] -eq 'logs' -and $a -notcontains '--follow') { '-NoFollow' }
    '-Yes'
}
function New-Engine([string[]]$arguments, [hashtable]$vars = @{}) {  # starts the tool with nothing to type into; what it says is read line by line
    $p = New-Object Diagnostics.Process
    $i = $p.StartInfo
    if ($Docker) { $arguments = @(ConvertTo-PsArgs $arguments) }
    if ($Docker -or $env:LARIS_ENGINE) {  # LARIS_ENGINE: a stand-in, for the tests
        $file = if ($env:LARIS_ENGINE) { $env:LARIS_ENGINE } else { Join-Path $Code 'enterprise\laris.ps1' }
        $i.FileName = Join-Path $PSHOME 'powershell.exe'; $i.Arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$file`" "
    }
    else { $i.FileName = Join-Path $Code 'runtime\python.exe'; $i.Arguments = "-X utf8 `"$(Join-Path $Code 'enterprise\win.py')`" " }
    $i.Arguments += (($arguments | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' ')
    $i.WorkingDirectory = $Root
    $i.UseShellExecute = $false; $i.CreateNoWindow = $true
    $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true
    $i.StandardOutputEncoding = [Text.Encoding]::UTF8; $i.StandardErrorEncoding = [Text.Encoding]::UTF8
    foreach ($k in $vars.Keys) { $i.EnvironmentVariables[$k] = [string]$vars[$k] }  # not on the command line, where other programs could read them
    [void]$p.Start()
    $p.StandardInput.Close()
    $p
}
function Test-TgNew { $Job -and $Job.Args[0] -eq 'chats' -and $Job.Args -contains 'new' }
function Test-Looking { $Job -and $Job.Quiet -and -not $Job.Busy -and ($Job.Args[0] -eq 'overview' -or $Job.Args[0] -eq 'signin' -or (Test-TgNew) -or ($Job.Args -join ' ') -in 'places --json', 'usage --json', 'ai --json', 'aitools --json', 'chats --json') }  # only reading for the page that is open, or waiting for the browser
function Update-Spin {  # a circle turns beside every text that says it is looking or measuring, and beside the name of a job that goes on
    foreach ($k in @($Ui.Keys)) { if ($k -like '?*Spin') { $x = $Ui[$k.Substring(0, $k.Length - 4)]; Show-If $Ui[$k] ([bool]$Job -and $x.Visibility -eq 'Visible' -and ($x.Text.EndsWith('...') -or ($k -eq 'JobTextSpin' -and -not $Job.Quiet))) } }
}
function Start-Job2([string]$title, [string[]]$arguments, [hashtable]$vars = @{}, [scriptblock]$done = $null, [bool]$quiet = $false) {
    if (Test-Looking) { if ($Job.Args[0] -eq 'signin') { Stop-Signin } elseif (Test-TgNew) { Stop-TgNew } else { try { $Job.Process.Kill() } catch { }; $script:Job = $null } }  # only looking: what the person wants goes first
    if ($Job) { return }
    $p = New-Engine $arguments $vars
    $script:Job = @{ Process = $p; Title = $title; Args = $arguments; Done = $done; Quiet = $quiet; Lines = New-Object Collections.Generic.List[string]; Error = ''; Out = $p.StandardOutput.ReadLineAsync(); Err = $p.StandardError.ReadLineAsync() }
    if (-not $quiet) {
        Show-If $Ui.BtnDetails $true
        $Ui.LogBox.Clear(); $Ui.WorkSteps.Children.Clear(); $script:StepAt = -1; Show-If $Ui.JobLine $false
        Add-Console $Ui.ConsoleBox "$(if ($Ui.ConsoleBox.Text) { "`n" })$(Get-Date -Format 'HH:mm:ss')  $Tool $($arguments -join ' ')"
        $Ui.JobText.Text = $title; $Ui.JobText.Foreground = '#1B2B25'
        $Ui.JobBar.IsIndeterminate = $true; Show-If $Ui.JobBar $true
        Show-If $Ui.JobPanel $true
    }
    Update-Enabled; Update-Spin
    $Timer.Start()
}
function Add-Console($box, [string]$t) {  # a line at the bottom; it stays in view unless somebody scrolled up to read
    $end = $box.VerticalOffset + $box.ViewportHeight -ge $box.ExtentHeight - 30
    $box.AppendText("$t`n")
    if ($box.LineCount -gt 4000) { $box.Text = $box.Text.Substring([int]($box.Text.Length / 2)) }
    if ($end) { $box.ScrollToEnd() }
}
function Remove-Color([string]$t) { $t -replace '\x1b\[[0-9;?]*[A-Za-z]', '' }
function Set-StepMark([string]$t, [string]$color) {  # of the step that was going on
    if ($StepAt -ge 0) { $m = $Ui.WorkSteps.Children[$StepAt].Children[0]; $m.Text = $t; $m.Foreground = $color }
}
function Add-Step([string]$name, [int]$no = 0) {  # no: "3" of "== 3/6 ...". Steps that were not needed count as done
    Set-StepMark 'Done' '#00563F'
    $script:StepAt++
    while ($no -and $StepAt -lt $no - 1 -and $StepAt -lt $Ui.WorkSteps.Children.Count) { Set-StepMark 'Done' '#00563F'; $script:StepAt++ }
    if ($StepAt -ge $Ui.WorkSteps.Children.Count) { Add-StepRow $name } else { $Ui.WorkSteps.Children[$StepAt].Children[1].Text = $name }
    Set-StepMark 'Now' '#7A4B00'
}
function Add-StepRow([string]$name) {  # also for what is still to come
    $row = New-Object Windows.Controls.DockPanel; $row.Margin = '0,0,0,8'
    $m = New-Text 'Next' '#52635C' $true; $m.Width = 70
    [void]$row.Children.Add($m); [void]$row.Children.Add((New-Text $name))
    [void]$Ui.WorkSteps.Children.Add($row)
}
function Add-JobLine([string]$raw) {
    $t = Remove-Color $raw
    $Job.Lines.Add($t)
    if ($t -cmatch '^OPEN (https?://[A-Za-z0-9.:-]+/#/installer\?code=([A-Z]{4}-[A-Z]{4}))$') { Show-Waiting $Matches[1] $Matches[2] }
    if ($t -cmatch '^OPEN (https://t\.me/\w+\?start=own_\w+)$') { Show-TgWaiting $Matches[1] }
    if ($t -like 'SIGNED {*') { $Job.Busy = $true; Update-Enabled }  # from here on it may be changing the licence: not to be stopped half way
    if ($t.StartsWith('ERROR: ')) { $Job.Error = ConvertTo-WindowWords $t.Substring(7) }
    if ($Job.Quiet) { return }
    if ($t -match '^== (?:(\d+)/(\d+) )?(.+)$') {
        $Ui.JobText.Text = $Matches[3]
        Add-Step $Matches[3] $Matches[1]; Show-If $Ui.JobLine $false
        if ($Matches[1]) { $Ui.JobBar.IsIndeterminate = $false; $Ui.JobBar.Maximum = [int]$Matches[2]; $Ui.JobBar.Value = [int]$Matches[1] - 0.5; $Ui.JobText.Text = "Step $($Matches[1]) of $($Matches[2]): $($Matches[3])" }
    }
    elseif ($t -match '^(\d+) of (\d+) MB$') { $Ui.JobBar.IsIndeterminate = $false; $Ui.JobBar.Maximum = [int]$Matches[2]; $Ui.JobBar.Value = [int]$Matches[1]; $Ui.JobText.Text = "Downloading: $([math]::Floor(100 * $Matches[1] / [math]::Max(1, $Matches[2])))%"; $Ui.JobLine.Text = $t; Show-If $Ui.JobLine $true }
    elseif ($t.Trim() -and -not $t.StartsWith('ERROR: ')) { $Ui.JobLine.Text = $t.Trim(); Show-If $Ui.JobLine $true }  # what it is busy with right now
    Add-Console $Ui.LogBox $t; Add-Console $Ui.ConsoleBox $t
}
function Step-Job {  # called by the timer: take the lines that have arrived, and finish when the program has
    if (-not $Job) { $Timer.Stop(); return }
    foreach ($k in 'Out', 'Err') {
        $reader = if ($k -eq 'Out') { $Job.Process.StandardOutput } else { $Job.Process.StandardError }
        for ($n = 0; $n -lt 200 -and $Job[$k] -and $Job[$k].IsCompleted; $n++) {
            $line = $Job[$k].Result
            if ($null -eq $line) { $Job[$k] = $null } else { Add-JobLine $line; $Job[$k] = $reader.ReadLineAsync() }
        }
    }
    if ($Job.Out -or $Job.Err -or -not $Job.Process.HasExited) { return }
    $Timer.Stop()
    $j = $Job; $script:Job = $null
    $j.Ok = $j.Process.ExitCode -eq 0
    if (-not $j.Quiet) {
        Show-If $Ui.JobBar $false; Show-If $Ui.JobLine $false
        if ($j.Ok) { Set-StepMark 'Done' '#00563F' } else { Set-StepMark 'Stopped' '#B3261E' }
        if ($j.Ok) { $Ui.JobText.Text = "Done: $($j.Title)" }
        else { $Ui.JobText.Text = $(if ($j.Error) { $j.Error } else { "$($j.Title): not finished. See the details." }); $Ui.JobText.Foreground = '#B3261E' }
    }
    $j.Process.Dispose()
    Update-Enabled
    if ($j.Done) { & $j.Done $j }
    Update-Spin
}
# ---------------------------------------------------------------- the console: the same commands, typed, and the server's log as it is written
$script:Tool = if ($Docker) { 'laris.ps1' } else { 'laris.cmd' }
$script:Typed = New-Object Collections.Generic.List[string]
$script:TypedAt = 0
$script:Live = $null
$script:LiveLines = New-Object Collections.Generic.List[object]  # what came in, also the lines that are not shown now
$script:LevelFile = Join-Path $Root 'run\log-levels'  # the choice is kept
function Get-LogLevel([string]$t, [string]$before) {  # as level_of in win.py: a line without a level belongs to the line before it
    $t = $t.Substring(0, [math]::Min(110, $t.Length))
    if ($t -cmatch '\b(DEBUG\d?|INFO|LOG|NOTICE|WARNING|WARN|ERROR|FATAL|PANIC|CRITICAL)\b(?=:|\s)' -or $t -match '"level":"(\w+)"') {
        switch -Regex ($Matches[1].ToUpper()) { '^DEBUG' { return 'DEBUG' } '^(INFO|LOG|NOTICE)$' { return 'INFO' } '^WARN' { return 'WARNING' } default { return 'ERROR' } }
    }
    if ($t -cmatch '^(\[\w+\] )?(Traceback |\S+T\S+ .* failed: )') { 'ERROR' } elseif ($t -like '* ended with code *') { 'WARNING' } else { $before }
}
function Get-ShownLevels { if ($Ui.CkAll.IsChecked) { @() } else { @(foreach ($k in 'Info', 'Warning', 'Error') { if ($Ui["Ck$k"].IsChecked) { $k.ToUpper() } }) } }
function Add-Live([string]$t) {
    $script:LiveLevel = Get-LogLevel $t $LiveLevel
    if ($LiveLines.Count -ge 4000) { $LiveLines.RemoveRange(0, 1000) }
    $LiveLines.Add(@($LiveLevel, $t))
    if ($Ui.CkAll.IsChecked -or (Get-ShownLevels) -contains $LiveLevel) { Add-Console $Ui.LiveBox $t }
}
function Update-Levels {  # the same lines again, through the new choice
    foreach ($k in 'CkInfo', 'CkWarning', 'CkError') { $Ui[$k].IsEnabled = -not $Ui.CkAll.IsChecked }
    $want = Get-ShownLevels
    $show = @($LiveLines | Where-Object { $Ui.CkAll.IsChecked -or $want -contains $_[0] } | ForEach-Object { $_[1] })
    $Ui.LiveBox.Text = ($show | ForEach-Object { "$_`n" }) -join ''
    $Ui.LiveBox.ScrollToEnd()
    $Ui.LevelText.Text = if ($Ui.CkAll.IsChecked) { '' } elseif (-not $want.Count) { 'Choose at least one.' } else { "$($show.Count) of $($LiveLines.Count) lines" }
    if (Test-Path (Split-Path $LevelFile)) { [IO.File]::WriteAllText($LevelFile, $(if ($Ui.CkAll.IsChecked) { 'ALL' } else { $want -join ',' })) }
}
function Start-Typed {
    $line = $Ui.InCommand.Text.Trim()
    if ($Job -or -not $line) { return }
    $a = @([regex]::Matches($line, '"([^"]*)"|\S+') | ForEach-Object { if ($_.Value[0] -eq '"') { $_.Groups[1].Value } else { $_.Value } } | Where-Object { $_ })
    if ($a.Count -and $a[0] -match '^(.*\\)?laris(\.(cmd|ps1|sh))?$') { $a = @($a | Select-Object -Skip 1) }
    if (-not $a.Count) { $a = @('help') }
    $Ui.InCommand.Clear()
    if (@($a | Where-Object { $_ -match '"' -or $_ -match '\s.*\\$' }).Count) { Add-Console $Ui.ConsoleBox 'Put double quotes around a whole word only, and leave out a backslash at its end.'; return }
    if ($a[0] -in 'serve', 'app') { Add-Console $Ui.ConsoleBox "$($a[0]) is what LARIS runs for itself. Use start."; return }
    if ($a[0] -eq 'logs' -and ($a -contains '-f' -or $a -contains '--follow')) { $Ui.RbLive.IsChecked = $true; return }
    $vars = @{}  # a value that may be secret goes through the environment, and is not written on the screen
    if ($a[0] -eq 'config' -and $a.Count -gt 3 -and $a[1] -eq 'set') { $vars.LARIS_VALUE = $a[3..($a.Count - 1)] -join ' '; $a = $a[0..2]; $line = $a -join ' ' }
    elseif ($a[0] -eq 'ai' -and $a.Count -gt 2 -and $a[1] -eq 'own') { $vars.LARIS_VALUE = $a[2]; $a = $a[0..1]; $line = $a -join ' ' }
    $Typed.Add($line); $script:TypedAt = $Typed.Count
    Show-Log $false
    Start-Job2 $line $a $vars { param($j) Show-If $Ui.JobPanel $false; [void]$Ui.InCommand.Focus(); if ($j.Args[0] -notin 'help', 'status', 'version', 'logs') { Update-Status } }
}
function Step-Typed([int]$by) {  # the arrow keys walk through what was typed before
    $script:TypedAt = [math]::Max(0, [math]::Min($Typed.Count, $TypedAt + $by))
    $Ui.InCommand.Text = if ($TypedAt -lt $Typed.Count) { $Typed[$TypedAt] } else { '' }
    $Ui.InCommand.CaretIndex = $Ui.InCommand.Text.Length
}
function Stop-Live {
    if (-not $Live) { return }
    $l = $Live; $script:Live = $null; $LiveTimer.Stop()
    # with everything it started: the Docker edition has docker.exe underneath
    try { if (-not $l.Process.HasExited) { & "$env:SystemRoot\System32\taskkill.exe" /PID $l.Process.Id /T /F 2>&1 | Out-Null } } catch { }
    $l.Process.Dispose()
}
function Update-Live {  # the log is followed only while it is on the screen
    $on = [bool]$Ui.RbLive.IsChecked
    Show-If $Ui.LiveBox $on; Show-If $Ui.ConsoleBox (-not $on); Show-If $Ui.CommandArea (-not $on); Show-If $Ui.LivePart $on; Show-If $Ui.LevelRow $on
    Stop-Live
    if (-not $on -or $Page -ne 'Console') { return }
    $LiveLines.Clear(); $script:LiveLevel = 'INFO'; Update-Levels
    $p = New-Engine @('logs', [string]$Ui.LivePart.SelectedItem.Tag, '--follow')
    $script:Live = @{ Process = $p; Out = $p.StandardOutput.ReadLineAsync(); Err = $p.StandardError.ReadLineAsync() }
    $LiveTimer.Start()
}
function Step-Live {
    if (-not $Live) { return }
    foreach ($k in 'Out', 'Err') {
        $reader = if ($k -eq 'Out') { $Live.Process.StandardOutput } else { $Live.Process.StandardError }
        for ($n = 0; $n -lt 300 -and $Live[$k] -and $Live[$k].IsCompleted; $n++) {
            $line = $Live[$k].Result
            if ($null -eq $line) { $Live[$k] = $null } else { Add-Live (Remove-Color $line); $Live[$k] = $reader.ReadLineAsync() }
        }
    }
    if (-not $Ui.CkAll.IsChecked) { $w = Get-ShownLevels; if ($w.Count) { $Ui.LevelText.Text = "$(@($LiveLines | Where-Object { $w -contains $_[0] }).Count) of $($LiveLines.Count) lines" } }
    if (-not $Live.Out -and -not $Live.Err) { Stop-Live; Add-Console $Ui.LiveBox 'The log has ended. Choose it again to go on.' }
}
$script:LiveTimer = New-Object Windows.Threading.DispatcherTimer
$LiveTimer.Interval = [TimeSpan]::FromMilliseconds(250)
$LiveTimer.Add_Tick({ Step-Live })
function Get-ShownConsole { if ($Ui.RbLive.IsChecked) { $Ui.LiveBox } else { $Ui.ConsoleBox } }
function Open-Shell {
    if ($Docker) {
        $f = (Join-Path $Code 'enterprise\laris.ps1') -replace "'", "''"
        Start-Process (Join-Path $PSHOME 'powershell.exe') -WorkingDirectory $Root -ArgumentList '-NoProfile', '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', "`"function laris { & '$f' @args }; laris help; '  Type: laris status'`""
    } else {
        $path = $env:PATH; $env:PATH = "$Root;$path"  # for this window only: some computers do not look in the current folder
        try { Start-Process $env:ComSpec -WorkingDirectory $Root -ArgumentList '/k', 'title LARIS Enterprise & laris.cmd help & echo. & echo Type: laris status' } finally { $env:PATH = $path }
    }
}

$script:Timer = New-Object Windows.Threading.DispatcherTimer
$Timer.Interval = [TimeSpan]::FromMilliseconds(120)
$Timer.Add_Tick({ Step-Job })

# ---------------------------------------------------------------- pages
function Update-Enabled {
    $idle = -not $Job -or (Test-Looking)
    $Ui.Pages.IsEnabled = $idle -or $Page -eq 'Console'  # the console can be read while something runs
    $Ui.BtnRun.IsEnabled = $idle
    $Ui.BtnBack.IsEnabled = $idle
    $Ui.BtnNext.IsEnabled = $idle -and ($Page -ne 'Check' -or $script:ChecksPass)
    if ($Status) {
        $up = $Status.ready
        Show-If $Ui.BtnOpen $up; Show-If $Ui.BtnRestart $up; Show-If $Ui.BtnStart (-not $up)
        $Ui.BtnStop.IsEnabled = [bool]$Status.running
        $Ui.BtnRollback.IsEnabled = [bool]$Status.previous; $Ui.CkWithData.IsEnabled = [bool]$Status.previous
        $Ui.RollbackText.Text = if ($Status.previous) { "Version $($Status.previous) was kept from before the last update." } else { 'There is no previous version yet: no update has been installed since LARIS was set up.' }
    }
}
function Show-Page([string]$name) {
    $script:Page = $name
    foreach ($k in @($Ui.Keys)) { if ($k -like 'Page?*' -and $k -ne 'Pages') { Show-If $Ui[$k] ($k -eq "Page$name") } }
    $Ui.Scroll.ScrollToTop()
    Show-If $Ui.FormError $false
    $at = -1
    for ($i = 0; $i -lt $Steps.Count; $i++) { if ($Steps[$i][0] -eq $name) { $at = $i } }
    $wizard = $at -ge 0
    Set-Icon $(if ($wizard) { 'laris-setup.ico' } else { 'laris.ico' })  # grey while it is still the setup
    Show-If $Ui.StepList $wizard; Show-If $Ui.NavList (-not $wizard); Show-If $Ui.Footer ($wizard -and $name -ne 'Work')
    if ($wizard) {
        $Ui.StepList.Children.Clear()
        for ($i = 0; $i -lt $Steps.Count; $i++) {
            $row = New-Object Windows.Controls.StackPanel; $row.Orientation = 'Horizontal'; $row.Margin = '0,0,0,14'
            $tag = New-Object Windows.Controls.Border; $tag.Width = 8; $tag.Height = 8; $tag.CornerRadius = 1; $tag.Margin = '0,1,10,0'  # the amber tag of the LARIS logo marks where you are
            $tag.Background = if ($i -eq $at) { '#F2B134' } else { 'Transparent' }
            [void]$row.Children.Add($tag)
            [void]$row.Children.Add((New-Text $Steps[$i][1] $(if ($i -gt $at) { '#C4DBD2' } else { '#FFFFFF' }) ($i -eq $at)))
            [Windows.Automation.AutomationProperties]::SetName($row, "$($Steps[$i][1])$(if ($i -eq $at) { ', current step' } elseif ($i -lt $at) { ', done' })")
            [void]$Ui.StepList.Children.Add($row)
        }
        Show-If $Ui.BtnBack ($at -ge 1 -and $name -ne 'Done')
        $Ui.BtnNext.Content = @{ Review = '_Install LARIS'; Done = '_Open LARIS' }[$name]
        if (-not $Ui.BtnNext.Content) { $Ui.BtnNext.Content = '_Next' }
        $first = @{ Licence = 'BtnSignin'; Business = 'InBusiness'; Address = 'RbLocal' }[$name]
        if ($first) { [void]$Ui[$first].Focus() }
    }
    if ($name -eq 'Backups') { Update-Dumps; Update-Places }
    if ($name -eq 'Usage') { Update-Usage }
    if ($name -eq 'Ai') { Update-Ai }; if ($name -eq 'Chats') { Update-Chats }; if ($name -eq 'Control') { Update-Control; $ControlTimer.Start() } else { $ControlTimer.Stop() }
    if ($name -eq 'Review') { Update-Review }
    if ($name -eq 'News') { Update-News }
    Update-Live
    Update-Enabled
}
function Update-News {  # enterprise\CHANGELOG.md, every version in it, newest first
    if ($Ui.NewsList.Children.Count) { return }
    $f = Join-Path $Code 'enterprise\CHANGELOG.md'
    $lines = if (Test-Path $f) { [IO.File]::ReadAllLines($f) } else { @('The list of changes is missing from this copy.') }
    foreach ($l in $lines | Where-Object { $_ -and $_ -notlike '# *' }) {
        $t = New-Text ($l -replace '^(#+|-) ', "$(if ($l[0] -eq '-') { [string][char]0x2022 + ' ' })") '#1B2B25' ($l[0] -eq '#')
        $t.Margin = if ($l[0] -eq '#') { '0,16,0,6' } else { '0,0,0,6' }
        if ($l -like '## *') { $t.Text = "Build $($t.Text)"; $t.FontSize = 18 }
        [void]$Ui.NewsList.Children.Add($t)
    }
}
function Get-ShownStatus($c) { @{ PASS = @('OK', '#00563F'); WARN = @('Look at', '#7A4B00'); FAIL = @('Fix', '#B3261E') }[$c] }
function Add-Finding($panel, [string]$level, [string]$text, [string]$fix = '') {
    $g = New-Object Windows.Controls.Grid; $g.Margin = '0,0,0,10'
    foreach ($w in '70', '*') { $c = New-Object Windows.Controls.ColumnDefinition; $c.Width = $w; $g.ColumnDefinitions.Add($c) }
    $s = Get-ShownStatus $level
    [void]$g.Children.Add((New-Text $s[0] $s[1] $true))
    $b = New-Object Windows.Controls.StackPanel; [Windows.Controls.Grid]::SetColumn($b, 1)
    [void]$b.Children.Add((New-Text $text))
    if ($fix) { [void]$b.Children.Add((New-Text $fix '#52635C')) }
    [void]$g.Children.Add($b); [void]$panel.Children.Add($g)
}

# ---------------------------------------------------------------- the wizard
$script:ChecksPass = $false
$script:KeyShipped = Test-Path (Join-Path $Code 'enterprise\license_public.key')
function Start-Checks {
    $script:ChecksPass = $false
    $Ui.CheckList.Children.Clear(); [void]$Ui.CheckList.Children.Add((New-Text 'Checking...' '#52635C'))
    Start-Job2 'Checking this computer' @('check', '--json') @{} { param($j) Show-Checks $j } $true
}
function Show-Checks($j) {
    $Ui.CheckList.Children.Clear()
    $list = $null
    try { $list = ($j.Lines | Where-Object { $_.StartsWith('[{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    if (-not $list) { Add-Finding $Ui.CheckList FAIL 'This computer could not be checked.' $j.Error; $list = @() } else { $script:ChecksPass = -not ($list | Where-Object { $_.level -eq 'FAIL' }) }
    foreach ($c in $list) { Add-Finding $Ui.CheckList $c.level "$($c.name): $($c.message)" $c.fix }
    $need = @($list | ForEach-Object { $_.action })
    Show-If $Ui.BtnGetDocker ($need -contains 'get-docker'); Show-If $Ui.DockerNote ($need -contains 'get-docker'); Show-If $Ui.BtnStartDocker ($need -contains 'start-docker')
    Update-Enabled
}
function Test-Page([string]$name) {  # what is wrong with this page, or nothing
    switch ($name) {
        'Licence' {
            if (-not $Account -and -not $Ui.ByHand.IsExpanded) { [void]$Ui.BtnSignin.Focus(); return 'Sign in first. Do you have a licence key already, or no internet here? Open the part at the bottom.' }
            if ($Account) { return }
            if (-not $KeyShipped -and ($Ui.InKey.Text -replace '\s', '') -notmatch '^[A-Za-z0-9+/]{43}=$') { [void]$Ui.InKey.Focus(); return 'The licence public key is 44 characters and ends in =. Copy it again from our message.' }
            if ($Ui.InEmail.Text.Trim() -notmatch '^[^@\s"]+@[^@\s"]+\.[^@\s"]+$') { [void]$Ui.InEmail.Focus(); return "Enter the owner's email address, the one your licence key was issued to." }
            if ($Ui.InFirstLicence.Text.Trim() -and -not (Get-KeyEmail $Ui.InFirstLicence.Text)) { [void]$Ui.InFirstLicence.Focus(); return 'That is not a whole licence key. Copy it again from our email: it starts with LARIS1.' }
        }
        'Business' {
            foreach ($f in @(@('InBusiness', 'the business name'), @('InOwner', "the owner's name"), @('InUser', 'a user name'))) {
                $v = $Ui[$f[0]].Text.Trim()
                if (-not $v) { [void]$Ui[$f[0]].Focus(); return "Enter $($f[1])." }
                if ($v -match '"' -or $v -match '\\$' -or $v -match '^-') { [void]$Ui[$f[0]].Focus(); return "In $($f[1]), leave out double quotes, a hyphen at the start and a backslash at the end. You can change names in LARIS later." }
            }
        }
        'Address' {
            if ($Ui.RbDomain.IsChecked -and $Ui.InDomain.Text.Trim() -notmatch '^[A-Za-z0-9]([A-Za-z0-9-]*\.)+[A-Za-z0-9-]*[A-Za-z0-9]$') { [void]$Ui.InDomain.Focus(); return 'Enter the web address like laris.yourcompany.com, with no https:// and no slash.' }
        }
    }
}
function Set-Rows($g, $rows) {  # name and value, one row each
    $g.Children.Clear(); $g.RowDefinitions.Clear(); $g.ColumnDefinitions.Clear()
    foreach ($w in '130', '*') { $c = New-Object Windows.Controls.ColumnDefinition; $c.Width = $w; $g.ColumnDefinitions.Add($c) }
    for ($i = 0; $i -lt $rows.Count; $i++) {
        $g.RowDefinitions.Add((New-Object Windows.Controls.RowDefinition))
        foreach ($k in 0, 1) { $t = New-Text $rows[$i][$k] $(if ($k) { '#1B2B25' } else { '#52635C' }); $t.Margin = '0,4,8,4'; [Windows.Controls.Grid]::SetRow($t, $i); [Windows.Controls.Grid]::SetColumn($t, $k); [void]$g.Children.Add($t) }
    }
}
function Update-Review {
    Set-Rows $Ui.ReviewGrid @(
        @('Business', $Ui.InBusiness.Text.Trim()), @('Owner', "$($Ui.InOwner.Text.Trim()) ($($Ui.InEmail.Text.Trim()))"), @('User name', $Ui.InUser.Text.Trim()),
        @('Address', $(if ($Ui.RbDomain.IsChecked) { "https://$($Ui.InDomain.Text.Trim())" } else { 'http://127.0.0.1:5000 (this computer only)' })),
        @('Licence', $(if ($Account.found) { "$($Account.plan), $($Account.seats) people" } elseif (-not $Account -and $Ui.InFirstLicence.Text.Trim()) { 'The key you pasted' } else { 'None yet: LARIS opens for reading only until there is one' })), @('Licence check', $(if ($Ui.RbOffline.IsChecked) { 'Offline' } else { 'Online, every 15 minutes' })), @('Folder', $Root))
}
function New-Password {  # easy to type: no look-alike characters, in groups of five (about 98 bits)
    $abc = 'abcdefghjkmnpqrstuvwxyz23456789'; $b = New-Object byte[] 1; $out = ''
    $r = [Security.Cryptography.RandomNumberGenerator]::Create()
    while ($out.Length -lt 20) { $r.GetBytes($b); if ($b[0] -lt 248) { $out += $abc[$b[0] % 31] } }
    $r.Dispose()
    $out -replace '(.{5})(?=.)', '$1-'
}
function Start-Install {
    if (-not $Password) { $script:Password = New-Password }
    $a = @('install', '--owner-user', $Ui.InUser.Text.Trim(), '--owner-email', $Ui.InEmail.Text.Trim())
    if (Test-Path (Join-Path $Root '.env')) { $a += '--force' }  # an install that stopped halfway: go on with it
    if (-not $KeyShipped -and -not $Account) { $a += '--public-key', ($Ui.InKey.Text -replace '\s', '') }
    if ($Ui.RbDomain.IsChecked) { $a += '--domain', $Ui.InDomain.Text.Trim() }
    if ($Ui.RbOffline.IsChecked) { $a += '--offline' }
    if ($Ui.CkPath.IsChecked) { $a += '--add-path' }
    Show-Page 'Work'
    $Ui.WorkTitle.Text = 'Installing LARIS'; Show-If $Ui.WorkText $true; Show-If $Ui.WorkError $false
    Show-Log $true
    Start-Job2 'Installing LARIS' $a @{ LARIS_LICENCE_KEY = $(if ($Account) { '' } else { $Ui.InFirstLicence.Text -replace '\s', '' }); LARIS_BUSINESS = $Ui.InBusiness.Text.Trim(); LARIS_OWNER_NAME = $Ui.InOwner.Text.Trim(); LARIS_OWNER_PASSWORD = $Password } {
        param($j)
        if ($j.Ok) {
            $Ui.OutUrl.Text = if ($Ui.RbDomain.IsChecked) { "https://$($Ui.InDomain.Text.Trim())" } else { 'http://127.0.0.1:5000' }
            $Ui.OutUser.Text = $Ui.InUser.Text.Trim(); $Ui.OutPassword.Text = $Password
            Show-If $Ui.JobPanel $false
            $Ui.NextText.Text = "1. $(if ($j.Lines -match 'licence is in use already') { 'Open LARIS and sign in. Your licence is in use already.' } else { 'Open LARIS and sign in. Your licence comes next: Licence and owner, in this window.' })" + ($Ui.NextText.Text -replace '^[^\n]*')
            Show-Page 'Done'
        } else {
            $Ui.WorkTitle.Text = 'Setup stopped'; Show-If $Ui.WorkText $false
            $Ui.WorkError.Text = "$(if ($j.Error) { $j.Error } else { 'Something went wrong. The details below say what.' }) Go back and install again: what is already done is kept."
            Show-If $Ui.WorkError $true
            Show-If $Ui.Footer $true; Show-If $Ui.BtnBack $true; $Ui.BtnNext.Content = '_Try again'
        }
    }
}
function Move-Next {
    if ($Job -and -not (Test-Looking)) { return }
    $why = Test-Page $Page
    if ($why) { $Ui.FormError.Text = $why; Show-If $Ui.FormError $true; return }
    switch ($Page) {
        'Check' { Show-Page 'Licence' } 'Licence' { Show-Page 'Business' } 'Business' { Show-Page 'Address' } 'Address' { Show-Page 'Review' }
        'Review' { Start-Install } 'Work' { Start-Install }
        'Done' { Open-Laris $Ui.OutUrl.Text; $script:Password = ''; $Ui.OutPassword.Clear(); Show-Panel }
    }
}
function Move-Back {
    if ($Job -and -not (Test-Looking)) { return }
    if ($Page -eq 'Work') { Show-If $Ui.JobPanel $false }
    $to = @{ Licence = 'Check'; Business = 'Licence'; Address = 'Business'; Review = 'Address'; Work = 'Review' }[$Page]
    if ($to) { Show-Page $to }
}

# ---------------------------------------------------------------- signing in with a LARIS account, in the browser
$script:Account = $null  # who signed in during the setup: email, name, business, plan, seats, found
function Get-KeyEmail([string]$k) {  # the address inside a licence key, or nothing
    try {
        $p = ($k -replace '\s', '').Split('.'); if ($p.Count -ne 3 -or $p[0] -ne 'LARIS1') { return }
        $b = $p[1].Replace('-', '+').Replace('_', '/'); $b += '=' * ((4 - $b.Length % 4) % 4)
        "$(([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)) | ConvertFrom-Json).email)"
    } catch { }
}
function Start-Signin {
    $script:Account = $null; Show-If $Ui.FormError $false
    $Ui.SigninTitle.Text = 'Opening our website...'; $Ui.SigninCode.Text = ''; $Ui.SigninText.Text = ''; Show-If $Ui.SigninCode $false; Show-If $Ui.AskBox $false; Show-If $Ui.SigninBox $true
    $Ui.OwnerSignin.Text = 'Opening our website...'; Show-If $Ui.OwnerSignin $true
    Start-Job2 'Signing in' @('signin', '--json') @{} { param($j) Show-Signin $j } $true
}
function Show-Waiting([string]$url, [string]$code) {
    $script:SigninUrl = $url
    $Ui.SigninTitle.Text = 'Waiting for you in the browser'; $Ui.SigninCode.Text = $code; Show-If $Ui.SigninCode $true
    $Ui.SigninText.Text = 'The page shows this same code. Press Allow there, then come back here.'
    $Ui.OwnerSignin.Text = "Waiting for you in the browser. The page shows the code $code. Press Allow there."
    foreach ($b in 'BtnSigninStop', 'BtnSigninAgain', 'BtnOwnerStop', 'BtnOwnerAgain') { Show-If $Ui[$b] $true }
    Open-Site $url
}
function Stop-Waiting { foreach ($b in 'BtnSigninStop', 'BtnSigninAgain', 'BtnOwnerStop', 'BtnOwnerAgain') { Show-If $Ui[$b] $false }; Show-If $Ui.SigninCode $false }
function Show-Signin($j) {
    Stop-Waiting
    [void]$Window.Activate()  # the person comes from the browser
    $got = $null
    try { $got = ($j.Lines | Where-Object { $_ -like 'SIGNED {*' } | Select-Object -Last 1).Substring(7) | ConvertFrom-Json } catch { }
    if ($got -and $Status -and $Status.finished) {  # LARIS is here already: the key is in use now, or an owner has to get that address first
        if ($j.Error -match '^this key was issued to (\S+), and no owner' -and $Status.whose.owner) {
            if (Ask-YesNo "This licence belongs to $($Matches[1]), and no owner here has that address.`n`nMake it the address of $($Status.whose.owner)? They sign in with it from now on, and get LARIS's emails there.") { Set-Licence '' @('licence', '--owner', $Status.whose.owner) }
            Show-If $Ui.OwnerSignin $false; return
        }
        $Ui.OwnerSignin.Text = if ($j.Error) { $j.Error } elseif ($got.found) { "Signed in as $($got.name) ($($got.email)). The licence $($got.plan), $($got.seats) people, is in use." } else { "No licence key found for $($got.email). Ask us for one, then sign in here again." }
        Update-Status; return
    }
    if (-not $got) {
        $Ui.SigninTitle.Text = 'Not signed in'; $Ui.SigninText.Text = $(if ($j.Error) { $j.Error } else { 'Press Sign in to try again.' }); $Ui.OwnerSignin.Text = $Ui.SigninText.Text; Show-If $Ui.AskBox $true
        return
    }
    $script:Account = $got
    $Ui.InEmail.Text = $got.email; if (-not $Ui.InBusiness.Text) { $Ui.InBusiness.Text = $got.business }; if (-not $Ui.InOwner.Text) { $Ui.InOwner.Text = $got.name }
    $Ui.BtnSignin.Content = 'Use another _account'
    if ($got.found) { $Ui.SigninTitle.Text = "Signed in as $($got.name)"; $Ui.SigninText.Text = "$($got.email)`nLicence found: $($got.plan), $($got.seats) people$(if ($got.until) { ", until $(([datetime]$got.until).ToString('d MMM yyyy'))" }).`nPress Next." }
    else { $Ui.SigninTitle.Text = "No licence key found for $($got.email)"; $Ui.SigninText.Text = 'Ask us for one. You can install LARIS now all the same: it opens for reading only until the licence is there, and Licence and owner in this window fetches it then.'; Show-If $Ui.AskBox $true }
    [void]$Ui.BtnNext.Focus()
}
function Stop-Signin { if ($Job -and $Job.Args[0] -eq 'signin') { try { $Job.Process.Kill() } catch { }; $script:Job = $null }; Stop-Waiting; Show-If $Ui.SigninBox $false; Show-If $Ui.OwnerSignin $false; Update-Enabled }

# ---------------------------------------------------------------- the control panel
function Open-Laris([string]$url) { if ($url -match '^https?://[A-Za-z0-9.:-]+$') { Start-Process $url } }
function Show-Log([bool]$on) { Show-If $Ui.LogBox $on; $Ui.BtnDetails.Content = if ($on) { 'Hide _details' } else { 'Show _details' } }
function Update-Status { Start-Job2 'Looking at LARIS' @('status', '--json') @{} { param($j) Show-Status $j } $true }
function Show-Whose($w) {  # whose LARIS this is: beside every page, in the title bar, and in full under Licence and owner
    Show-If $Ui.WhoseText ([bool]$w); Show-If $Ui.OwnerBox ([bool]$w); Show-If $Ui.OwnerNone (-not $w)
    $Window.Title = if ($w) { "LARIS Enterprise - $($w.business)" } else { 'LARIS Enterprise' }
    if (-not $w) { return }
    $Ui.WhoseText.Text = $w.business; $Ui.WhoseText.ToolTip = $w.text
    Set-Rows $Ui.OwnerGrid @(
        @('Business', "$($w.business)$(if ($w.more) { " and $($w.more) more" })"), @('Owner', $(if ($w.owner) { $w.owner } else { 'Nobody' })),
        @('Licence', $(if ($w.key) { "$(if ($w.plan) { $w.plan.Substring(0, 1).ToUpper() + $w.plan.Substring(1) }), key ending in $($w.key)" } else { 'No key yet' })), @($(if ($w.key) { 'Issued to' } else { 'Address' }), $(if ($w.email) { $w.email } else { 'None' })),
        @('This computer', $env:COMPUTERNAME), @('Folder', $Root))
}
function Show-Status($j) {
    $s = $null
    try { $s = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    if (-not $s) { $Ui.HomeTitle.Text = 'LARIS could not be checked'; $Ui.HomeText.Text = $j.Error; return }
    $script:Status = $s
    if (-not $Docker -and $s.finished -and -not $s.update -and $Mine -and $s.version -ne $Mine -and [int]$env:LARIS_OPENED -lt 3) { Restart-Window "LARIS is now $($s.version), so this window opened again."; return }  # updated in the night, by hand, or rolled back. Three times at most: never in circles
    if ($s.version -eq $Mine) { $env:LARIS_OPENED = '' }
    $Ui.VersionText.Text = "Build $($s.version)"
    Show-Whose $s.whose
    if ($s.ready) { $Ui.HomeTitle.Text = 'LARIS is running'; $Ui.HomeText.Text = "People open it at $($s.url)" }
    elseif ($Docker -and -not $s.docker) { $Ui.HomeTitle.Text = 'LARIS is off'; $Ui.HomeText.Text = 'Docker Desktop is not running. Start it from the Windows Start menu, wait until it says it is running, then press Start.' }
    elseif ($s.running) { $Ui.HomeTitle.Text = 'LARIS is not answering'; $Ui.HomeText.Text = 'It is on, but it does not answer yet. Wait a minute and press Refresh, or run the health check.' }
    else { $Ui.HomeTitle.Text = 'LARIS is off'; $Ui.HomeText.Text = 'Your data is safe. Press Start to bring LARIS back.' }
    $any = "$($s.anywhere)"
    $Ui.SetDomain.Text = if (-not $any -and $s.url -like 'https://*') { $s.url.Substring(8) } else { '' }
    $Ui.AnywhereText.Text = if ($any) { "On: people open this server from anywhere at https://$any, while this computer is on and online. Turning it off gives the address back." } else { 'Get an address of ours that leads to this computer. No domain, no router settings. LARIS and its data stay here, and it works while this computer is on.' }
    Show-If $Ui.AnywhereForm (-not $any); Show-If $Ui.BtnAnywhere (-not $any); Show-If $Ui.BtnAnywhereOff ([bool]$any)
    $site = [bool]$s.site
    $Ui.SiteText.Text = if ($site) { "On: people who are not signed in see your page first. Its files are in $($s.site)$(if ($s.php) { ', and .php pages run' }). A change shows as soon as you save it." } else { 'Off: people see the sign-in page first. Turn it on to start from a simple page with your name, opening hours and address, and change it as you like.' }
    foreach ($b in 'BtnSiteSee', 'BtnSiteFolder', 'BtnSitePhp', 'BtnSiteOff') { Show-If $Ui[$b] $site }
    Show-If $Ui.BtnSiteOn (-not $site); Show-If $Ui.BtnSiteChoose (-not $Docker)
    $Ui.BtnSitePhp.Content = if ($s.php) { 'Stop using PHP' } else { 'Use PHP' }
    $Ui.NowStart.Text = if ($Docker) { 'With Docker Desktop' } else { @{ boot = 'With the computer, before anybody signs in'; signin = 'When you sign in to Windows'; off = 'Not by itself' }["$($s.startup)"] }
    $Ui.NowDomain.Text = if ($Ui.SetDomain.Text) { $s.url } elseif ($any) { 'Not used: people come in through the address below' } else { 'None: LARIS opens on this computer only' }
    $Ui.NowAnywhere.Text = if ($any) { "On, at https://$any" } else { 'Off' }
    $Ui.NowSite.Text = if ($site) { 'On' } else { 'Off: people see the sign-in page first' }
    $Ui.NowPath.Text = if ($s.path) { 'On: works in every command window' } else { 'Off' }
    $night = $s.channel -eq 'nightly'; $Ui.RbNightly.IsChecked = $night; $Ui.RbRelease.IsChecked = -not $night
    $Ui.NowChannel.Text = if ($night) { 'Nightly: new versions first' } elseif ($s.release) { "Release, but you still run $($s.version) from Nightly" } else { 'Release' }
    Show-If $Ui.BackBox ([bool]$s.release)
    if ($s.release) { $Ui.BackText.Text = "You run $($s.version), and the newest release is $($s.release). You can stay: LARIS updates again when a release is newer than yours. Or go back to $($s.release) now." }
    foreach ($w in 'Boot', 'Signin', 'Off') { $Ui["RbStart$w"].IsChecked = "$($s.startup)" -eq $w }
    $Ui.CkAuto.IsChecked = [bool]$s.auto; Show-If $Ui.BtnAutoAt ([bool]$s.auto); if ($s.auto_at -and -not $Ui.InAutoAt.IsKeyboardFocused) { $Ui.InAutoAt.Text = $s.auto_at }
    if ($s.clock) { $Ui.ClockText.Text = "By the clock of this computer, not ours: it is $($s.clock) here now." }
    $Ui.CkPathNow.IsChecked = [bool]$s.path
    Show-If $Ui.BtnNetInstall ([bool]$s.newest)
    if ($s.newest) { $Ui.NetText.Text = "Version $($s.newest) is out. You run $($s.version)."; $Ui.BtnNetInstall.Content = "_Download and install $($s.newest)" }
    else { $Ui.NetText.Text = "You run $($s.version).$(if ($s.looked) { " Last checked $(([datetime]$s.looked).ToString('d MMM yyyy, HH:mm')): no newer version." })" }
    Show-If $Ui.BtnShowKey (Test-Path (Join-Path $Root 'backup-config\backup.key'))
    Update-Enabled
    if ($Page -eq 'Home' -and $s.finished) { Update-Facts }
    if ($Page -eq 'Backups') { Update-Places }
    if ($Page -eq 'Usage') { Update-Usage }
    if ($Page -eq 'Ai') { Update-Ai }; if ($Page -eq 'Chats') { Update-Chats }; if ($Page -eq 'Control') { Update-Control }
    if ($s.update -and -not $script:UpdateOffered) {  # a newer LARIS-Enterprise.exe was opened
        $script:UpdateOffered = $true
        if (Ask-YesNo "Update the LARIS$(if ($s.whose) { " of $($s.whose.business)" }) from $($s.version) to $($s.update)?`n`nYour data is backed up first. People cannot use LARIS for about a minute.") { Start-Updater $s.update @('switch') @('Backing up', "Starting version $($s.update)") }
    }
}
function Update-Facts { Start-Job2 'Looking at this server' @('overview', '--json') @{} { param($j) Show-Facts $j } $true }
function Show-Facts($j) {
    $o = $null
    try { $o = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    if (-not $o) { $Ui.FactsText.Text = 'The details could not be read. The health check says why.'; Show-If $Ui.FactsText $true; return }
    $Ui.FactList.Children.Clear()
    foreach ($r in $o.rows) {
        $d = New-Object Windows.Controls.DockPanel; $d.Margin = '0,7,0,7'
        $n = New-Text $r.name '#52635C'; $n.Width = 130; $n.Margin = '0,0,10,0'; [void]$d.Children.Add($n)
        if ($r.go) {
            $b = New-Object Windows.Controls.Button; $b.Content = "Open $(@{ Health = 'Health check'; Console = 'the log'; Owner = 'Licence and owner' }[$r.go])"; if ($b.Content -eq 'Open ') { $b.Content = "Open $($r.go)" }
            $b.Tag = $r.go; $b.Margin = '12,0,0,0'; $b.VerticalAlignment = 'Top'; [Windows.Controls.DockPanel]::SetDock($b, 'Right')
            $b.Add_Click({ param($s, $e) Open-Page $s.Tag })
            [void]$d.Children.Add($b)
        }
        if ($r.level -ne 'ok') { $m = New-Text $(if ($r.level -eq 'bad') { 'Problem' } else { 'Look at this' }) $(if ($r.level -eq 'bad') { '#A3261C' } else { '#7A4B00' }) $true; $p = New-Object Windows.Controls.StackPanel; [void]$p.Children.Add($m); [void]$p.Children.Add((New-Text $r.text)); [void]$d.Children.Add($p) }
        else { [void]$d.Children.Add((New-Text $r.text)) }
        [void]$Ui.FactList.Children.Add($d)
    }
    Show-If $Ui.FactsText $false; Show-If $Ui.FactsBox $true
    Show-If $Ui.TroubleBox (@($o.log).Count -gt 0); $Ui.TroubleText.Text = @($o.log) -join "`n"
}
function Open-Page([string]$name) {
    $Ui.NavList.SelectedItem = $Ui.NavList.Items | Where-Object { $_.Tag -eq $name }
    if ($name -eq 'Console') { $Ui.CkAll.IsChecked = $false; $Ui.CkInfo.IsChecked = $false; $Ui.CkWarning.IsChecked = $true; $Ui.CkError.IsChecked = $true; $Ui.RbLive.IsChecked = $true; Update-Levels }
}
function Show-Panel { $Ui.NavList.SelectedIndex = 0; Show-Page 'Home'; Update-Status }
function Start-Action([string]$title, [string[]]$a, [hashtable]$vars = @{}, [bool]$details = $false) {  # an action, then a fresh look at LARIS
    Show-Log $details
    Start-Job2 $title $a $vars { param($j) if ($Page -eq 'Backups') { Update-Dumps }; Update-Status }
}
# ---------------------------------------------------------------- the updater: this window becomes a small one that shows only the update, and then LARIS opens again in the new version
function Set-Compact([bool]$on) {
    Show-If $Ui.RailPanel (-not $on)
    if ($on) { $script:FullSize = @($Window.Width, $Window.Height, $Window.WindowState); $Window.WindowState = 'Normal'; $Window.MinWidth = 480; $Window.MinHeight = 400; $Window.Width = 620; $Window.Height = 480 }
    elseif ($FullSize) { $Window.MinWidth = 760; $Window.MinHeight = 560; $Window.Width = $FullSize[0]; $Window.Height = $FullSize[1]; $Window.WindowState = $FullSize[2]; $script:FullSize = $null }
}
function Start-Updater([string]$to, [string[]]$a, [string[]]$ahead) {
    if ($Job -and -not (Test-Looking)) { return }
    $script:Updating = $true; $script:UpdateOffered = $true; $script:UpdateTo = $to
    $Window.Title = 'Updating LARIS Enterprise'
    $Ui.WorkTitle.Text = "Updating to $(if ($to) { $to } else { 'the new version' })"
    $Ui.WorkText.Text = 'Your data is backed up first. People cannot use LARIS for about a minute at the end. This window closes by itself, and LARIS Enterprise opens again in the new version.'
    Show-If $Ui.WorkError $false; Show-If $Ui.BtnWorkBack $false
    Show-Page 'Work'; Show-If $Ui.StepList $false; Set-Icon 'laris.ico'; Set-Compact $true; Show-Log $false
    Start-Job2 'Updating LARIS' $a @{} { param($j)
        $script:Updating = $false
        if ($j.Ok) { Restart-Window "LARIS Enterprise is now $(if ($UpdateTo) { $UpdateTo } else { 'up to date' }). What's new says what changed." (@($j.Lines | Where-Object { $_ -like 'Your data was copied*' })[-1]); return }
        $Ui.WorkTitle.Text = 'The update was not finished'
        $Ui.WorkText.Text = 'You can go back and try again later.'
        $Ui.WorkError.Text = $Ui.JobText.Text; $Ui.JobText.Text = 'Show details has every line of it.'; $Ui.JobText.Foreground = '#1B2B25'; Show-If $Ui.WorkError $true; Show-If $Ui.BtnWorkBack $true; [void]$Ui.BtnWorkBack.Focus()
    }
    foreach ($x in $ahead) { Add-StepRow $x }
}
function Start-NetUpdate {  # the download goes on in this window; only then the updater takes over
    $to = "$($Status.newest)"; Show-Log $false
    Start-Job2 "Downloading version $to" @('update', '--download') @{} { param($j)
        $f = @($j.Lines | Where-Object { $_ -like 'FILE *' })[-1]
        $to = "$($Status.newest)"
        if ($j.Ok -and $f) { Start-Updater $to @('update', $f.Substring(5)) @('Checking the signature', "Unpacking version $to", 'Backing up', "Starting version $to") }
    }
}
function Restart-Window([string]$say = '', [string]$more = '') {  # opens LARIS Enterprise again, in the version that runs now
    $env:LARIS_SAY = $say; $env:LARIS_MORE = $more; $env:LARIS_OPENED = 1 + [int]$env:LARIS_OPENED
    $f = if ($Docker) { Join-Path $PSScriptRoot 'laris-gui.ps1' } else { Join-Path $Root 'open.ps1' }
    Start-Process (Join-Path $env:SystemRoot 'System32\conhost.exe') -WorkingDirectory ([Environment]::GetFolderPath('MyDocuments')) -ArgumentList "`"$(Join-Path $PSHOME 'powershell.exe')`" -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"$f`""
    $Window.Close()
}
function Update-Dumps {
    $Ui.DumpList.Items.Clear()
    $files = @(Get-ChildItem (Join-Path $Root 'backups') -Filter 'laris-*.sql.gz' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
    foreach ($f in $files) {
        $i = New-Object Windows.Controls.ListBoxItem
        $size = if ($f.Length -ge 1MB) { '{0:N1} MB' -f ($f.Length / 1MB) } else { '{0:N0} KB' -f [math]::Ceiling($f.Length / 1KB) }
        $i.Content = '{0:d MMM yyyy, HH:mm}   {1}{2}' -f $f.LastWriteTime, $size, $(if ($f.Name -like '*before-restore*') { '   (saved before a restore)' } elseif ($f.Name -like 'laris-from-*') { '   (fetched from a backup place)' })
        $i.Tag = $f.FullName; $i.Padding = '8,6'
        [void]$Ui.DumpList.Items.Add($i)
    }
    Show-If $Ui.DumpList ($files.Count -gt 0); Show-If $Ui.DumpEmpty ($files.Count -eq 0)
    $Ui.BtnRestore.IsEnabled = $false
}
function Update-Usage { $Ui.UsageText.Text = 'Measuring what LARIS uses...'; Show-If $Ui.UsageText $true; Start-Job2 'Measuring what LARIS uses' @('usage', '--json') @{} { param($j) Show-Usage $j } $true }
function Set-Bar($bar, $list, $items, $colors) {  # one bar, a piece for each kind, and under it what each piece is
    $bar.Children.Clear(); $bar.ColumnDefinitions.Clear(); $list.Children.Clear(); $n = 0
    foreach ($x in $items) {
        if ($x.bytes -gt 0) {
            $c = New-Object Windows.Controls.ColumnDefinition; $c.Width = New-Object Windows.GridLength ([double]$x.bytes), 'Star'; $c.MinWidth = 5; $bar.ColumnDefinitions.Add($c)
            $b = New-Object Windows.Controls.Border; $b.Background = $colors[$n]; $b.CornerRadius = 3; $b.Margin = '0,0,2,0'; $b.ToolTip = "$($x.name): $(Get-Size $x.bytes)"
            [Windows.Controls.Grid]::SetColumn($b, $bar.ColumnDefinitions.Count - 1); [void]$bar.Children.Add($b)
        }
        $row = New-Object Windows.Controls.DockPanel; $row.Margin = '0,3,0,3'
        $dot = New-Object Windows.Controls.Border; $dot.Width = 12; $dot.Height = 12; $dot.CornerRadius = 3; $dot.Background = $colors[$n]; $dot.Margin = '0,0,10,0'; [void]$row.Children.Add($dot)
        $v = New-Text $(if ($x.bytes) { Get-Size $x.bytes } else { 'nothing yet' }) '#1B2B25' $true; [Windows.Controls.DockPanel]::SetDock($v, 'Right'); [void]$row.Children.Add($v)
        [void]$row.Children.Add((New-Text $x.name)); [void]$list.Children.Add($row); $n++
    }
    [Windows.Automation.AutomationProperties]::SetName($bar, (($items | ForEach-Object { "$($_.name) $(Get-Size $_.bytes)" }) -join ', '))
}
function Show-Usage($j) {
    $u = $null
    try { $u = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    Show-If $Ui.UsageBox ([bool]$u); Show-If $Ui.UsageText (-not $u)
    if (-not $u) { $Ui.UsageText.Text = "What LARIS uses could not be measured. $($j.Error)"; return }
    $Ui.DiskTitle.Text = "On this computer: $(Get-Size (($u.disk | Measure-Object bytes -Sum).Sum))"
    Set-Bar $Ui.DiskBar $Ui.DiskList $u.disk @('#00563F', '#3E8E75', '#8CBFAE', '#B4C4BC')
    $Ui.DiskFree.Text = "$(Get-Size $u.free) of $(Get-Size $u.total) is free on this disk."
    $Ui.DataTitle.Text = "In the database: $($u.rows.ToString('N0')) records"
    Set-Bar $Ui.DataBar $Ui.DataList $u.data @('#257DE0', '#F47230', '#00B894', '#F2A600')
    if ($u.limits) { Show-Limits $u.limits }
    $Ui.UsagePlaces.Children.Clear()
    if (-not $u.places) { [void]$Ui.UsagePlaces.Children.Add((New-Text 'No copy has been made yet.' '#52635C')) }
    foreach ($p in $u.places) {
        $box = New-Object Windows.Controls.StackPanel; $box.Margin = '0,4,0,10'
        [void]$box.Children.Add((New-Text "$($p.name)$(if ($p.copies) { ": $(Get-Size $p.bytes)$(if ($p.limit) { " of $(Get-Size $p.limit)" }), $($p.copies) copies" })" '#1B2B25' $true))
        if ($p.limit) { $b = New-Object Windows.Controls.ProgressBar; $b.Height = 10; $b.Maximum = $p.limit; $b.Value = [math]::Min([double]$p.bytes, $p.limit); $b.Margin = '0,4,0,4'; $b.Foreground = '#00563F'; [Windows.Automation.AutomationProperties]::SetName($b, "$($p.name), space used"); [void]$box.Children.Add($b) }
        $when = "$(if ($p.last_ok) { "Last copy $(([datetime]$p.last_ok).ToString('d MMM yyyy, HH:mm'))." } else { 'No copy yet.' }) $(if (-not $p.on) { 'Paused.' } elseif ($p.next) { "Next one $(([datetime]$p.next).ToString('d MMM, HH:mm'))." })"
        [void]$box.Children.Add((New-Text $when '#52635C'))
        if ($p.ok -eq $false) { [void]$box.Children.Add((New-Text "The last try failed: $($p.error)" '#B3261E')) }
        [void]$Ui.UsagePlaces.Children.Add($box)
    }
}
# ---- limits and alerts (scripts/limits.py)
$AlertWords = @{
    telegram = @('', 'It goes to every owner who has linked their Telegram: in LARIS, Account, Link my Telegram. Connect your bot first, under Telegram, WhatsApp.')
    whatsapp = @('WhatsApp _number, with the country code', 'Connect your WhatsApp Business account first. WhatsApp lets a business write only within 24 hours after you wrote to it, or with an approved template, so Telegram or email is surer.')
    email    = @('Email _address, or up to five with commas', 'Email must be set up on this server.')
    hook     = @('Web address _of the channel', 'Make an incoming webhook in the channel and paste its address. Whoever has it can write there, so it is kept encrypted.')
}
function Show-AlertKind { $k = $AlertWords[$Ui.AlertKind.SelectedItem.Tag]; if ($k[0]) { $Ui.AlertLabel.Content = $k[0] }; Show-If $Ui.AlertLabel ([bool]$k[0]); Show-If $Ui.InAlertTo ([bool]$k[0]); $Ui.AlertHint.Text = $k[1]; $Ui.InAlertTo.Clear() }
function Show-Limits($l) {
    $n = $l.now; $k = $l.limits; $m = $l.machine
    $Ui.LimitNow.Children.Clear()
    foreach ($x in @(
            @('Processor', $n.cpu, $(if ($k.cores) { $k.cores } else { $m.cores }), $(if ($null -ne $n.cpu) { "{0:0.0} of {1} cores{2}" -f $n.cpu, $(if ($k.cores) { $k.cores } else { $m.cores }), $(if (-not $k.cores) { ', no limit' }) })),
            @('Memory', $n.memory, $(if ($k.memory) { $k.memory * 1GB } else { $m.memory }), $(if ($null -ne $n.memory) { "$(Get-Size $n.memory) of $(Get-Size $(if ($k.memory) { $k.memory * 1GB } else { $m.memory }))$(if (-not $k.memory) { ', no limit of yours' })" })),
            @('Storage', $n.disk, $(if ($k.disk) { $k.disk * 1GB } else { $m.disk }), $(if ($null -ne $n.disk) { "$(Get-Size $n.disk) of $(Get-Size $(if ($k.disk) { $k.disk * 1GB } else { $m.disk }))$(if (-not $k.disk) { ', no limit' })" })))) {
        $row = New-Object Windows.Controls.DockPanel; $row.Margin = '0,4,0,3'
        $t = if ($x[3]) { $x[3] } else { 'measured a minute after LARIS starts' }
        $v = New-Text $t '#1B2B25' $true; [Windows.Controls.DockPanel]::SetDock($v, 'Right'); [void]$row.Children.Add($v); [void]$row.Children.Add((New-Text $x[0])); [void]$Ui.LimitNow.Children.Add($row)
        if ($x[3]) {
            $b = New-Object Windows.Controls.ProgressBar; $b.Height = 8; $b.Maximum = [double]$x[2]; $b.Value = [math]::Min([double]$x[1], [double]$x[2]); $b.Margin = '0,0,0,6'
            $b.Foreground = if ([double]$x[1] -ge [double]$x[2] * $k.at / 100) { '#B3261E' } else { '#00563F' }; [Windows.Automation.AutomationProperties]::SetName($b, "$($x[0]): $t"); [void]$Ui.LimitNow.Children.Add($b)
        }
    }
    $Ui.LimitOpen.Text = (@($l.open | Where-Object { $_ }) | ForEach-Object { $_.text }) -join "`n"; Show-If $Ui.LimitOpen ([bool]$Ui.LimitOpen.Text)
    $Ui.InCores.Text = if ($k.cores) { "$($k.cores)" } else { '' }; $Ui.InMemory.Text = if ($k.memory) { "$($k.memory)" } else { '' }; $Ui.InDisk.Text = if ($k.disk) { "$($k.disk)" } else { '' }; $Ui.InAlertAt.Text = "$($k.at)"
    $script:LimitsWere = $k
    $Ui.AlertList.Children.Clear(); $to = $l.to
    foreach ($x in @(@('telegram', $(if ($to.telegram) { 'Telegram' })), @('whatsapp', $(if ($to.whatsapp) { "WhatsApp $($to.whatsapp)" })), @('email', (@($to.email) -join ', ')), @('hook', $(if ($to.hook) { "Channel at $($to.hook)" })))) {
        if (-not $x[1]) { continue }
        $row = New-Object Windows.Controls.DockPanel; $row.Margin = '0,2,0,6'
        $b = New-Object Windows.Controls.Button; $b.Content = 'Stop'; $b.Tag = $x[0]; $b.Margin = '10,0,0,0'; [Windows.Automation.AutomationProperties]::SetName($b, "Stop writing to $($x[1])"); [Windows.Controls.DockPanel]::SetDock($b, 'Right')
        $b.Add_Click({ param($s) Start-Limits 'Stopping these alerts' @('tell', $s.Tag, 'off') }); [void]$row.Children.Add($b)
        $w = New-Text $x[1] '#1B2B25' $true; $w.VerticalAlignment = 'Center'; [void]$row.Children.Add($w); [void]$Ui.AlertList.Children.Add($row)
    }
    if (-not $Ui.AlertList.Children.Count) { [void]$Ui.AlertList.Children.Add((New-Text 'Nobody is told yet. What is wrong is then shown only here and in LARIS.' '#52635C')) }
    Show-If $Ui.BtnAlertTest ($Ui.AlertList.Children[0] -is [Windows.Controls.DockPanel])
}
function Start-Limits([string]$title, [string[]]$a, [hashtable]$vars = @{}) { Show-Log $false; Start-Job2 $title (@('limits') + $a) $vars { param($j) if ($j.Ok) { $Ui.InAlertTo.Clear() }; Update-Status } }
function Save-Limits {
    $a = @(); $was = $LimitsWere
    foreach ($x in @(@('InCores', '--cores', $was.cores, 'Processor cores'), @('InMemory', '--memory', $was.memory, 'Memory'), @('InDisk', '--disk', $was.disk, 'Storage'), @('InAlertAt', '--at', $was.at, 'The percent'))) {
        $v = $Ui[$x[0]].Text.Trim() -replace ',', '.'; if (-not $v) { $v = '0' }
        if ($v -notmatch '^\d{1,6}(\.\d{1,2})?$') { Say-Wrong "$($x[3]): write a number, or leave it empty."; return }
        if ([double]$v -ne [double]$x[2]) { $a += $x[1], $v }
    }
    if (-not $a) { Say-Wrong 'Nothing was changed yet.'; return }
    if (($a -contains '--cores' -or $a -contains '--memory') -and -not (Ask-YesNo "Save these limits?`n`nLARIS starts again with them. People cannot use it for about a minute.")) { return }
    Start-Limits 'Saving the limits' $a
}
function Add-Alert {
    $k = $Ui.AlertKind.SelectedItem.Tag; $v = $Ui.InAlertTo.Text.Trim()
    if ($k -ne 'telegram' -and -not $v) { Say-Wrong 'Write where it should go first.'; return }
    $a = @('tell', $k); $vars = @{}
    switch ($k) { 'whatsapp' { $a += '--number', ($v -replace '[^\d]', '') } 'email' { $a += '--to', ($v -replace '\s', '') } 'hook' { $vars.LARIS_VALUE = $v } }
    Start-Limits 'Sending a first message there' $a $vars
}
# ---- AI services (scripts/ai.py)
function Update-Ai { Start-Job2 'Looking at your AI services' @('ai', '--json') @{} { param($j) Show-Ai $j } $true }
function Show-Ai($j) {
    $o = $null
    try { $o = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    $was = if ($Ui.AiList.SelectedItem) { $Ui.AiList.SelectedItem.Tag.id }
    $Ui.AiList.Items.Clear()
    $all = @($o.services | Where-Object { $_ }); Show-If $Ui.AiList ([bool]$all); Show-If $Ui.AiEmpty (-not $all); Show-If $Ui.BtnAiTestAll ($all.Count -gt 1)
    $Ui.AiEmpty.Text = if ($o) { 'No AI service yet, so nothing is sent anywhere and LARIS works without AI.' } else { "Your AI services could not be read. Is LARIS running? $($j.Error)" }
    $cloud = [bool]($all | Where-Object { $_.url -like '*/api/cloud/v1' }); Show-If $Ui.BtnAiCloud (-not $cloud); Show-If $Ui.AiCloudText (-not $cloud)
    foreach ($x in $all) {
        $for = @(if ($x.text) { "Messages: $($x.text)" }; if ($x.photo) { "photos: $($x.photo)" }; if ($x.voice) { "voice notes: $($x.voice)" }) -join ', '
        $n = "$(if (-not $x.on) { 'Paused. ' })$($x.used) call$(if ($x.used -ne 1) { 's' }) this month$(if ($x.limit) { " of at most $($x.limit)" })."
        $say = if ($x.error) { "Did not work the last time: $($x.error)." } elseif ($x.limit -and $x.used -ge $x.limit) { 'Your limit is reached; the next service is asked.' } elseif ($x.warn -and $x.used -ge $x.warn) { "You wanted to know from $($x.warn) calls." }
        $box = New-Object Windows.Controls.StackPanel; $box.Margin = '4,6,4,6'
        [void]$box.Children.Add((New-Text "$($Ui.AiList.Items.Count + 1). $($x.name)  -  $($x.url -replace '^https?://', '')" '#1B2B25' $true))
        [void]$box.Children.Add((New-Text $for '#52635C'))
        [void]$box.Children.Add((New-Text $n '#52635C'))
        if ($say) { [void]$box.Children.Add((New-Text $say '#B3261E')) }
        $i = New-Object Windows.Controls.ListBoxItem; $i.Content = $box; $i.Tag = $x
        [Windows.Automation.AutomationProperties]::SetName($i, "$($x.name). $for. $n $say")
        [void]$Ui.AiList.Items.Add($i)
        if ($x.id -eq $was) { $Ui.AiList.SelectedItem = $i }
    }
    Update-AiButtons
}
function Update-AiButtons {
    $i = $Ui.AiList.SelectedItem; Show-If $Ui.AiButtons ([bool]$i)
    if (-not $i) { return }
    Show-If $Ui.BtnAiUp ($Ui.AiList.SelectedIndex -gt 0)
    $Ui.BtnAiOff.Content = if ($i.Tag.on) { 'Pau_se' } else { '_Start again' }
}
# ---- AI control: what an AI tool on this computer may do with this server (enterprise\aitools.py)
$script:ControlTimer = New-Object Windows.Threading.DispatcherTimer
$ControlTimer.Interval = [TimeSpan]::FromSeconds(10)
$ControlTimer.Add_Tick({ if (-not $Job -and $Window.IsActive) { Update-Control } })  # a question from an AI tool shows by itself
function Update-Control { Start-Job2 'Looking at your AI tools' @('aitools', '--json') @{} { param($j) Show-Control $j } $true }
function Show-Control($j) {
    $o = $null
    try { $o = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    $Ui.CkControl.IsEnabled = [bool]$o; $Ui.BtnControlAdd.IsEnabled = [bool]$o
    if (-not $o) { $Ui.ControlEmpty.Text = "Your AI tools could not be read. $($j.Error)"; Show-If $Ui.ControlEmpty $true; return }
    $script:Control = $o; $Ui.CkControl.IsChecked = [bool]$o.on
    Show-If $Ui.ControlOffBox (-not $o.on -and @($o.connections | Where-Object { $_ }).Count -gt 0); Show-If $Ui.ControlKeyOff (-not $o.on)
    $asks = @($o.asks | Where-Object { $_ }); Show-If $Ui.WaitBox ([bool]$asks)
    $now = ($asks | ForEach-Object { $_.no }) -join ','
    if ($now -ne $script:AsksShown) {  # the buttons stay where they are while nothing changed
        $script:AsksShown = $now; $Ui.WaitList.Children.Clear()
        foreach ($x in $asks) {
            [void]$Ui.WaitList.Children.Add((New-Text "$($x.name) wants to: $($x.what)" '#1B2B25' $true))
            $row = New-Object Windows.Controls.WrapPanel; $row.Margin = '0,6,0,10'
            foreach ($b in @('Allow once', 'yes'), @('Refuse', 'no')) {
                $n = New-Object Windows.Controls.Button; $n.Content = $b[0]; $n.Tag = @($b[1], "$($x.no)")
                [Windows.Automation.AutomationProperties]::SetName($n, "$($b[0]): $($x.what), for $($x.name)")
                $n.Add_Click({ param($s, $e) Start-Action 'Sending your answer' @('aitools', $s.Tag[0], $s.Tag[1]) }); [void]$row.Children.Add($n)
            }
            [void]$Ui.WaitList.Children.Add($row)
        }
    }
    $was = if ($Ui.ControlList.SelectedItem) { $Ui.ControlList.SelectedItem.Tag.id }
    $Ui.ControlList.Items.Clear()
    $all = @($o.connections | Where-Object { $_ }); Show-If $Ui.ControlList ([bool]$all); Show-If $Ui.ControlEmpty (-not $all)
    $Ui.ControlEmpty.Text = 'No AI tool yet, so none can do anything here.'
    foreach ($x in $all) {
        $look = @($o.tools | Where-Object { -not $_.change -and $x.may.($_.id) -ne 'off' }).Count; $do = @($o.tools | Where-Object { $_.change -and $x.may.($_.id) -eq 'on' }).Count; $ask = @($o.tools | Where-Object { $x.may.($_.id) -eq 'ask' }).Count
        $may = "May look at $look things and do $do by itself. Asks you first for $ask."
        $say = if ($x.paused) { 'Paused.' } elseif ($x.over) { "Ended on $($x.until)." } elseif ($x.until) { "Until $($x.until)." }
        $box = New-Object Windows.Controls.StackPanel; $box.Margin = '4,6,4,6'
        [void]$box.Children.Add((New-Text $x.name '#1B2B25' $true)); [void]$box.Children.Add((New-Text $may '#52635C'))
        if ($say) { [void]$box.Children.Add((New-Text $say $(if ($x.paused -or $x.over) { '#B3261E' } else { '#52635C' }))) }
        $i = New-Object Windows.Controls.ListBoxItem; $i.Content = $box; $i.Tag = $x
        [Windows.Automation.AutomationProperties]::SetName($i, "$($x.name). $may $say")
        [void]$Ui.ControlList.Items.Add($i)
        if ($x.id -eq $was) { $Ui.ControlList.SelectedItem = $i }
    }
    $log = @($o.log | Where-Object { $_ }); [array]::Reverse($log)
    $Ui.ControlLog.Text = if ($log) { ($log | ForEach-Object { $l = $_; $w = @($o.tools | Where-Object { $_.id -eq $l.tool })[0].name; $v = @($l.args.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value)" }) -join ', '
        (@("$($l.at)".Substring(0, 16).Replace('T', ' '), $l.conn, $(if ($w) { "$w$(if ($v) { " ($v)" })" }), $l.what) | Where-Object { $_ }) -join '  ' }) -join "`n" } else { 'Nothing yet.' }
    Update-ControlButtons
}
function Update-ControlButtons {
    $i = $Ui.ControlList.SelectedItem; Show-If $Ui.ControlButtons ([bool]$i)
    if ($i) { $Ui.BtnControlPause.Content = if ($i.Tag.paused) { '_Start again' } else { 'Pau_se' } }
}
function Set-ControlChoices($may) { foreach ($t in @($script:MayBoxes.Keys)) { $v = "$($may.$t)"; $b = $script:MayBoxes[$t]; $b.SelectedItem = @($b.Items | Where-Object { $_.Tag -eq $v -or ($v -eq 'on' -and $_.Tag -eq 'ask' -and $b.Items.Count -eq 2) })[0]; if (-not $b.SelectedItem) { $b.SelectedIndex = 0 } } }
function Show-ControlForm($x) {  # $null: a new one
    Show-Log $false
    $script:ChangingControl = $x; $script:MayBoxes = @{}; $script:HideBoxes = @{}
    $Ui.ControlTitle.Text = if ($x) { "What $($x.name) may do" } else { 'Add an AI tool' }
    $Ui.BtnControlSave.Content = if ($x) { '_Save changes' } else { 'Add thi_s AI tool' }
    Show-If $Ui.ControlNew (-not $x); Show-If $Ui.ControlKeyBox $false
    foreach ($p in 'MayLook', 'MayChange', 'HideList') { $Ui[$p].Children.Clear() }
    foreach ($t in $Control.tools) {
        $row = New-Object Windows.Controls.DockPanel; $row.Margin = '0,0,0,8'
        $c = New-Object Windows.Controls.ComboBox; $c.Width = 150; $c.Height = 32; $c.VerticalContentAlignment = 'Center'; $c.VerticalAlignment = 'Top'; $c.Margin = '12,0,0,0'
        foreach ($v in @('No', 'off'), @('Ask me each time', 'ask'), @('Yes', 'on')) { if ($v[1] -ne 'on' -or -not $t.always_ask) { $n = New-Object Windows.Controls.ComboBoxItem; $n.Content = $v[0]; $n.Tag = $v[1]; [void]$c.Items.Add($n) } }
        if (-not $t.change) { $c.Items.RemoveAt(1) }  # looking is allowed or not
        [Windows.Automation.AutomationProperties]::SetName($c, $t.name); [Windows.Automation.AutomationProperties]::SetHelpText($c, $t.about)
        [Windows.Controls.DockPanel]::SetDock($c, 'Right'); [void]$row.Children.Add($c)
        $w = New-Object Windows.Controls.StackPanel; [void]$w.Children.Add((New-Text $t.name '#1B2B25' $true)); [void]$w.Children.Add((New-Text $t.about '#52635C')); [void]$row.Children.Add($w)
        [void]$Ui[$(if ($t.change) { 'MayChange' } else { 'MayLook' })].Children.Add($row); $script:MayBoxes[$t.id] = $c
    }
    foreach ($h in $Control.hide.PSObject.Properties) {
        $k = New-Object Windows.Controls.CheckBox; $k.Content = $h.Value.Substring(0, 1).ToUpper() + $h.Value.Substring(1); $k.IsChecked = -not $x -or $x.hide -contains $h.Name
        [void]$Ui.HideList.Children.Add($k); $script:HideBoxes[$h.Name] = $k
    }
    $Ui.InControlName.Text = if ($x) { $x.name } else { 'Claude' }; $Ui.InControlWords.Text = "$(@($x.words) -join '; ')"; $Ui.InControlHour.Text = if ($x) { "$($x.per_hour)" } else { '10' }; $Ui.InControlUntil.Text = "$($x.until)"
    if ($x) { Set-ControlChoices $x.may } else { $Ui.ControlPreset.SelectedIndex = -1; $Ui.ControlPreset.SelectedIndex = 0 }
    Show-If $Ui.ControlForm $true; if ($x) { [void]$script:MayBoxes['status'].Focus() } else { [void]$Ui.InControlName.Focus() }
    $Ui.Scroll.UpdateLayout(); $Ui.Scroll.ScrollToVerticalOffset($Ui.Scroll.VerticalOffset + $Ui.ControlTitle.TranslatePoint((New-Object Windows.Point 0, 0), $Ui.Scroll).Y - 20); $Ui.Scroll.UpdateLayout()  # a long form: its title at the top
}
function Save-Control {
    $x = $script:ChangingControl; $n = $Ui.InControlName.Text.Trim(); $h = $Ui.InControlHour.Text.Trim(); $u = $Ui.InControlUntil.Text.Trim(); $d = [datetime]::MinValue
    if ($n -notmatch '^[^"-][^"]{0,39}$') { Say-Wrong 'Give the AI tool a name first.'; return }
    if ($h -notmatch '^\d{1,3}$|^1000$') { Say-Wrong 'A number of changes an hour from 0 to 1000.'; return }
    if ($u -and -not [datetime]::TryParseExact($u, 'yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture, 'None', [ref]$d)) { Say-Wrong 'Write the day like 2027-01-31, or leave it empty.'; return }
    $a = @('aitools', $(if ($x) { 'change' } else { 'add' }), $n)
    foreach ($v in 'on', 'ask', 'off') { $t = @($Control.tools | Where-Object { $script:MayBoxes[$_.id].SelectedItem.Tag -eq $v } | ForEach-Object { $_.id }) -join ','; if ($t) { $a += "--$v", $t } }
    $hide = @($Control.hide.PSObject.Properties | Where-Object { $script:HideBoxes[$_.Name].IsChecked } | ForEach-Object { $_.Name }) -join ','
    $a += '--hide', $(if ($hide) { $hide } else { 'none' }), "--words=$($Ui.InControlWords.Text.Trim() -replace '"', '')", '--until', $(if ($u) { $u } else { 'never' }), '--per-hour', $h
    Start-Control $(if ($x) { "Changing $n" } else { "Adding $n" }) $a
}
function Start-Control([string]$title, [string[]]$a) {  # adding, changing, a new key: the key is in the answer, once
    Show-Log $false
    Start-Job2 $title $a @{} {
        param($j)
        if ($j.Ok) {
            Show-If $Ui.ControlForm $false
            $i = [array]::IndexOf(@($j.Lines), @($j.Lines | Where-Object { $_ -like 'Claude Code*' })[0]); $key = $i -ge 0
            if ($key) { $Ui.ControlKey.Text = (@($j.Lines)[$i..($j.Lines.Count - 1)] -join "`n").Trim(); $script:ControlLine = @($j.Lines | Where-Object { $_ -match '^\s+claude mcp add' })[0].Trim() }
            Show-If $Ui.ControlKeyBox $key
            if ($key) { $Ui.ControlKeyBox.UpdateLayout(); $Ui.ControlKeyBox.BringIntoView(); $Ui.BtnControlCopy.Content = 'Copy the line for Claude Code'; [void]$Ui.BtnControlCopy.Focus() }
        }
        Update-Control
    }
}
function Show-AiForm($x) {  # $null: a new service
    Show-Log $false
    $script:ChangingAi = $x; $cloud = $x -and $x.url -like '*/api/cloud/v1'
    $Ui.AiTitle.Text = if ($x) { "Change $($x.name)" } else { 'Add a service' }
    $Ui.BtnAiSave.Content = if ($x) { '_Save changes' } else { 'Add thi_s service' }
    Show-If $Ui.AiKind (-not $x)
    foreach ($b in 'InAiUrl', 'InAiKey', 'InAiText', 'InAiPhoto', 'InAiVoice', 'BtnAiModels') { $Ui[$b].IsEnabled = -not $cloud }  # LARIS chooses these
    foreach ($b in 'InAiText', 'InAiPhoto', 'InAiVoice') { $Ui[$b].Items.Clear() }
    $Ui.InAiName.Text = "$($x.name)"; $Ui.InAiUrl.Text = "$($x.url)"; $Ui.InAiText.Text = "$($x.text)"; $Ui.InAiPhoto.Text = "$($x.photo)"; $Ui.InAiVoice.Text = "$($x.voice)"
    $Ui.InAiKey.Clear(); $Ui.CkAiAnyway.IsChecked = $false
    $Ui.InAiLimit.Text = if ($x.limit) { "$($x.limit)" } else { '' }; $Ui.InAiWarn.Text = if ($x.warn) { "$($x.warn)" } else { '' }
    $Ui.AiKeyText.Text = if ($cloud) { 'Your licence key opens it.' } elseif ($x.has_key) { 'A key is saved. Leave this empty to keep it.' } else { 'From your account at the service. AI on this computer needs none.' }
    if (-not $x) { $Ui.AiPreset.SelectedIndex = -1; $Ui.AiPreset.SelectedIndex = 0 }
    Show-If $Ui.AiForm $true; $Ui.AiForm.UpdateLayout(); $Ui.AiForm.BringIntoView(); [void]$(if ($x) { $Ui.InAiName } else { $Ui.AiPreset }).Focus()
}
function Set-AiPreset {
    if (-not $Ui.AiPreset.SelectedItem) { return }
    $url, $name = "$($Ui.AiPreset.SelectedItem.Tag)" -split '\|'
    $Ui.InAiUrl.Text = $url; $Ui.InAiName.Text = $name
    $m = if ($name -eq 'ILMU') { 'ilmu-mini-v3.3', 'ilmu-vision-v1.3', 'ilmu-asr-v4.2' } else { '', '', '' }
    foreach ($i in 0..2) { $b = $Ui[@('InAiText', 'InAiPhoto', 'InAiVoice')[$i]]; $b.Items.Clear(); $b.Text = $m[$i] }
}
function Find-AiModels {
    $u = $Ui.InAiUrl.Text.Trim(); $k = $Ui.InAiKey.Password.Trim()
    if ($u -notmatch '^https?://\S+$') { Say-Wrong 'Write the address first. It starts with https://, or http:// for one on this computer.'; return }
    Start-Job2 'Asking the service which models it has' @('ai', 'models', $u) $(if ($k) { @{ LARIS_VALUE = $k } } else { @{} }) {
        param($j)
        if (-not $j.Ok) { return }
        $names = @($j.Lines | Where-Object { $_ -match '^\S+$' })
        foreach ($b in 'InAiText', 'InAiPhoto', 'InAiVoice') { $t = $Ui[$b].Text; $Ui[$b].Items.Clear(); foreach ($n in $names) { [void]$Ui[$b].Items.Add($n) }; $Ui[$b].Text = $t }
        $Ui.JobText.Text = "It has $($names.Count) model$(if ($names.Count -ne 1) { 's' }). Choose them from the lists below."
    }
}
function Save-Ai {
    $x = $script:ChangingAi; $n = $Ui.InAiName.Text.Trim() -replace '"', ''; $u = $Ui.InAiUrl.Text.Trim(); $k = $Ui.InAiKey.Password.Trim(); $cloud = $x -and $x.url -like '*/api/cloud/v1'
    if (-not $n) { Say-Wrong 'Give the service a name, like My Ollama.'; return }
    if ($u -notmatch '^https?://[^\s"]+$') { Say-Wrong 'Write the address. It starts with https://, or http:// for one on this computer.'; return }
    foreach ($b in 'InAiLimit', 'InAiWarn') { if ($Ui[$b].Text.Trim() -notmatch '^\d{0,6}$') { Say-Wrong 'A number of calls is a whole number, or empty.'; return } }
    $m = @{}; foreach ($w in 'Text', 'Photo', 'Voice') { $m[$w] = $Ui["InAi$w"].Text.Trim() }
    if (-not $cloud -and -not ($m.Values | Where-Object { $_ })) { Say-Wrong 'Choose at least one model, for messages, photos or voice notes.'; return }
    if ($m.Values | Where-Object { $_ -match '[\s"]' -and -not $cloud }) { Say-Wrong 'The name of a model has no spaces.'; return }
    $a = @(if ($cloud) { } else { '--url', $u; foreach ($w in 'Text', 'Photo', 'Voice') { "--$($w.ToLower())"; if ($m[$w]) { $m[$w] } else { 'none' } } })
    $a += '--limit', "0$($Ui.InAiLimit.Text.Trim())", '--warn', "0$($Ui.InAiWarn.Text.Trim())"
    if ($Ui.CkAiAnyway.IsChecked) { $a += '--anyway' }
    if ($x) { $a = @('ai', 'change', $x.name) + $a; if ($n -ne $x.name) { $a += '--name', $n } } else { $a = @('ai', 'add', $n) + $a }
    Show-Log $false
    Start-Job2 $(if ($x) { "Changing $($x.name)" } else { "Trying $n, then adding it" }) $a $(if ($k) { @{ LARIS_VALUE = $k } } else { @{} }) {
        param($j)
        if (-not $j.Ok) { $Ui.JobText.Text = $Ui.JobText.Text -replace 'Save it all the same with --anyway\.', "Tick `"$($Ui.CkAiAnyway.Content)`" to save it all the same."; return }
        $Ui.InAiKey.Clear(); Show-If $Ui.AiForm $false
        Update-Status
    }
}
# ---- the business's own Telegram bot and WhatsApp Business account (scripts/chats.py)
function Update-Chats { Start-Job2 'Looking at what is connected' @('chats', '--json') @{} { param($j) Show-Chats $j } $true }
function Show-Chats($j) {
    $o = $null
    try { $o = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    $script:Shops = @($o.businesses | Where-Object { $_ })
    if (-not $Shops) {
        $Ui.TgText.Text = $Ui.WaText.Text = "This could not be read. Is LARIS running? $($j.Error)"
        foreach ($b in 'TgForm', 'TgButtons', 'WaForm', 'WaHook', 'WaButtons', 'ChatShopBox') { Show-If $Ui[$b] $false }
        return
    }
    $was = $Ui.ChatShop.SelectedIndex
    $Ui.ChatShop.Items.Clear(); foreach ($s in $Shops) { [void]$Ui.ChatShop.Items.Add($s.name) }
    Show-If $Ui.ChatShopBox ($Shops.Count -gt 1)
    $Ui.ChatShop.SelectedIndex = if ($was -ge 0 -and $was -lt $Shops.Count) { $was } else { 0 }
    Show-Shop
}
function Show-Shop {
    if ($Ui.ChatShop.SelectedIndex -lt 0) { return }
    $s = $Shops[$Ui.ChatShop.SelectedIndex]; $t = $s.telegram; $w = $s.whatsapp
    $script:Bots = @(if ($t.bots) { $t.bots } elseif ($t.connected) { $t }); $most = if ($t.most) { $t.most } else { 10 }
    $broken = @($Bots | Where-Object { -not $_.works })
    $Ui.TgText.Text = if (-not $Bots) { 'Not connected.' } elseif ($broken) { ($broken | ForEach-Object { "@$($_.username) does not work. $($_.error)" }) -join ' ' }
        elseif ($Bots.Count -eq 1) { "Connected: @$($t.username). Customers can write to it now, also when this computer has no web address." }
        else { "$($Bots.Count) of $most bots connected. Customers can write to each of them, also when this computer has no web address." }
    $Ui.TgText.Foreground = if ($broken) { '#B3261E' } else { '#1B2B25' }
    $was = $Ui.TgPick.SelectedIndex
    $Ui.TgPick.Items.Clear(); foreach ($b in $Bots) { [void]$Ui.TgPick.Items.Add("@$($b.username)$(if ($b -eq $Bots[0]) { ' (first bot)' })") }
    $Ui.TgPick.SelectedIndex = if ($was -ge 0 -and $was -lt $Bots.Count) { $was } elseif ($Bots) { 0 } else { -1 }
    Show-If $Ui.TgPickBox ($Bots.Count -gt 1); Show-If $Ui.TgButtons ([bool]$Bots)
    $room = $Bots.Count -lt $most; $again = [bool]($broken | Where-Object { $_.error -like '*again*' })
    Show-If $Ui.TgAdd $room; Show-If $Ui.TgForm (-not $Bots -or $again); Show-If $Ui.BtnTgToken ($Bots -and $room -and -not $again)
    $Ui.BtnTgNew.Content = if ($Bots) { 'Create _another bot in Telegram' } else { 'Create a bot in T_elegram' }
    $bad = $w.connected -and -not $w.readable; $name = "$($w.number)$(if ($w.name) { ", $($w.name)" })"
    $Ui.WaText.Text = if (-not $w.connected) { 'Not connected.' } elseif ($bad) { 'The saved token cannot be read any more. Connect the account again.' }
        elseif (-not $w.can_receive) { "Connected: $name. LARIS can send, but messages cannot come in yet: Meta delivers them only to a public web address, and this LARIS has none." }
        elseif ($w.heard_at) { "Connected: $name. Messages come in; Meta last called on $($w.heard_at)." } else { "Connected: $name. One step is left before messages come in." }
    $Ui.WaText.Foreground = if ($bad) { '#B3261E' } else { '#1B2B25' }
    Show-If $Ui.WaForm ($bad -or -not $w.connected); Show-If $Ui.WaButtons $w.connected
    Show-If $Ui.WaHook ($w.connected -and $w.callback -and -not $bad); $Ui.WaCallback.Text = "$($w.callback)"; $Ui.WaVerify.Text = "$($w.verify_token)"
    Show-If $Ui.BtnWaAddress ($w.connected -and -not $w.can_receive)
}
function Start-Chat([string]$title, [string[]]$a, [hashtable]$vars = @{}, [string[]]$clear = @()) {
    if ($Shops.Count -gt 1) { $a += '--business', "$($Ui.ChatShop.SelectedItem)" }
    $script:ClearChat = $clear
    Show-Log $false
    Start-Job2 $title (@('chats') + $a) $vars { param($j) if ($j.Ok) { foreach ($b in $ClearChat) { $Ui[$b].Clear() } }; Update-Status }
}
# The LARIS bot in Telegram makes the bot (src/own_bots.py): it opens Telegram and waits, and any other button ends the waiting
function Start-TgNew {
    if (-not (Test-Looking) -and $Job) { return }
    $a = @('chats', 'telegram', 'new'); if ($Shops.Count -gt 1) { $a += '--business', "$($Ui.ChatShop.SelectedItem)" }
    Start-Job2 'Creating a bot in Telegram' $a @{} { param($j) Stop-TgNew; [void]$Window.Activate(); if ($j.Ok) { $Ui.JobText.Text = 'Done: your new bot is connected'; $Ui.JobText.Foreground = '#1B2B25'; Update-Chats } else { Say-Wrong "$(if ($j.Error) { $j.Error } else { 'The bot was not created. Try again.' })" } } $true
    $Ui.TgWaitText.Text = 'Asking LARIS for a link...'; Show-If $Ui.TgWait $true; Show-If $Ui.BtnTgAgain $false; Update-Spin
}
function Show-TgWaiting([string]$url) {
    $script:TgUrl = $url
    $Ui.TgWaitText.Text = 'Telegram opens the LARIS bot. Press Start there, then the button, and confirm the name of your bot. LARIS connects it here by itself. Waiting for you...'
    Show-If $Ui.BtnTgAgain $true; Open-Site $url
}
function Stop-TgNew { if (Test-TgNew) { try { $Job.Process.Kill() } catch { }; $script:Job = $null }; Show-If $Ui.TgWait $false; Update-Enabled; Update-Spin }
function Connect-Tg {
    $k = $Ui.InTgToken.Password.Trim()
    if ($k -notmatch '^\d{5,}:[\w-]{30,}$') { Say-Wrong 'That is not a whole bot token. Copy it from BotFather: numbers, a colon, then letters.'; return }
    Start-Chat 'Asking Telegram, then connecting the bot' @('telegram') @{ LARIS_VALUE = $k } @('InTgToken')
}
function Connect-Wa {
    $n = $Ui.InWaNumber.Text.Trim(); $k = $Ui.InWaToken.Password.Trim(); $s = $Ui.InWaSecret.Password.Trim()
    if ($n -notmatch '^\d{5,32}$') { Say-Wrong 'The phone number ID has digits only. It is not the phone number itself.'; return }
    if (-not $k -or -not $s) { Say-Wrong 'WhatsApp needs both: the access token and the app secret.'; return }
    Start-Chat 'Asking WhatsApp, then connecting the number' @('whatsapp', '--number', $n) @{ LARIS_VALUE = $k; LARIS_VALUE2 = $s } @('InWaNumber', 'InWaToken', 'InWaSecret')
}
function Update-Places { Start-Job2 'Looking at your backup places' @('places', '--json') @{} { param($j) Show-Places $j } $true }
function Get-Size($n) { if ($n -ge 1GB) { '{0:N1} GB' -f ($n / 1GB) } elseif ($n -ge 1MB) { '{0:N0} MB' -f ($n / 1MB) } else { '{0:N0} KB' -f [math]::Ceiling($n / 1KB) } }
function Show-Places($j) {
    $o = $null
    try { $o = ($j.Lines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1 | ConvertFrom-Json) } catch { }
    $was = if ($Ui.PlaceList.SelectedItem) { $Ui.PlaceList.SelectedItem.Tag.id }
    $Ui.PlaceList.Items.Clear()
    Show-If $Ui.PlaceList ([bool]$o); Show-If $Ui.PlaceEmpty (-not $o)
    if (-not $o) { $Ui.PlaceEmpty.Text = "Your backup places could not be read. $($j.Error)"; Update-PlaceButtons; return }
    $words = @{ files = 'photos and files'; settings = 'settings'; site = 'home page' }
    foreach ($p in $o.places) {
        $plan = if (-not $p.on) { 'Paused' } else {
            $d = if ($p.days) { "On $((@($p.days) | ForEach-Object { $_.Substring(0, 1).ToUpper() + $_.Substring(1) }) -join ', ')" } else { 'Every day' }
            if ($p.at) { "$d at $(@($p.at) -join ', ')" } else { 'Once a day' }
        }
        $last = if ($p.last_ok) { "Last copy $(([datetime]$p.last_ok).ToString('d MMM yyyy, HH:mm')).$(if ($p.copies) { " $($p.copies) copies, $(Get-Size $p.bytes)." })" } else { 'No copy yet.' }
        $box = New-Object Windows.Controls.StackPanel; $box.Margin = '4,6,4,6'
        [void]$box.Children.Add((New-Text "$($p.name)$(if ($p.where) { "  -  $($p.where)" })" '#1B2B25' $true))
        [void]$box.Children.Add((New-Text "$plan. $((@('Records') + @($p.what | ForEach-Object { $words[$_] })) -join ', '). Kept $($p.keep) days." '#52635C'))
        [void]$box.Children.Add((New-Text $(if ($p.ok -eq $false) { "The last try failed: $($p.error)$(if ($p.error -notmatch '[.?!]$') { '.' }) $last" } else { $last }) $(if ($p.ok -eq $false) { '#B3261E' } else { '#52635C' })))
        $i = New-Object Windows.Controls.ListBoxItem; $i.Content = $box; $i.Tag = $p
        [Windows.Automation.AutomationProperties]::SetName($i, "$($p.name). $plan. $last$(if ($p.ok -eq $false) { ' The last try failed.' })")
        [void]$Ui.PlaceList.Items.Add($i)
        if ($p.id -eq $was) { $Ui.PlaceList.SelectedItem = $i }
    }
    Update-PlaceButtons
}
function Update-PlaceButtons {
    $i = $Ui.PlaceList.SelectedItem; Show-If $Ui.PlaceButtons ([bool]$i)
    if (-not $i) { return }
    $here = $i.Tag.kind -eq 'here'
    foreach ($b in 'BtnPlaceTest', 'BtnPlaceGet', 'BtnPlaceOff', 'BtnPlaceRemove') { Show-If $Ui[$b] (-not $here) }
    Show-If $Ui.BtnPlaceUp ($Ui.PlaceList.SelectedIndex -gt 0)
    $Ui.BtnPlaceOff.Content = if ($i.Tag.on) { 'Pau_se' } else { '_Start again' }
}
function Update-PlaceKind { Show-If $Ui.PlaceFolderBox ([bool]$Ui.RbFolder.IsChecked); Show-If $Ui.PlaceStorageBox ([bool]$Ui.RbStorage.IsChecked); Show-If $Ui.PlaceCloudText ([bool]$Ui.RbPlaceCloud.IsChecked)
    if ($Ui.RbPlaceCloud.IsChecked -and -not $Ui.InPlace.Text) { $Ui.InPlace.Text = 'LARIS Cloud' } elseif (-not $Ui.RbPlaceCloud.IsChecked -and $Ui.InPlace.Text -eq 'LARIS Cloud') { $Ui.InPlace.Text = '' }
}
function Show-PlaceForm($p) {  # $null: a new place
    $script:Changing = $p
    $Ui.PlaceTitle.Text = if ($p) { "Change $($p.name)" } else { 'Add a place' }
    $Ui.BtnPlaceSave.Content = if ($p) { '_Save changes' } else { 'Add thi_s place' }
    $Ui.InPlace.Text = "$($p.name)"; $Ui.InTimes.Text = @($p.at) -join ', '; $Ui.InKeep.Text = if ($p) { "$($p.keep)" } else { '90' }
    foreach ($c in $Ui.DayRow.Children) { $c.IsChecked = -not $p.days -or @($p.days) -contains $c.Tag }
    $Ui.CkFiles.IsChecked = -not $p -or @($p.what) -contains 'files'; $Ui.CkSettings.IsChecked = @($p.what) -contains 'settings'; $Ui.CkSite.IsChecked = @($p.what) -contains 'site'
    Show-If $Ui.PlaceKind (-not $p); Show-If $Ui.PlaceWhat ($p.kind -ne 'here')
    if ($p) { Show-If $Ui.PlaceFolderBox $false; Show-If $Ui.PlaceStorageBox $false; Show-If $Ui.PlaceCloudText $false } else { Update-PlaceKind }
    Show-If $Ui.PlaceForm $true; $Ui.PlaceForm.UpdateLayout(); $Ui.PlaceForm.BringIntoView(); [void]$Ui.InPlace.Focus()
}
function Save-Place {
    $p = $script:Changing; $n = $Ui.InPlace.Text.Trim() -replace '"', ''; $times = $Ui.InTimes.Text.Trim() -replace '[\s,;]+', ','; $v = @{}
    if (-not $n) { Say-Wrong 'Give the place a name, like Shop USB.'; return }
    if ($times -and @($times.Trim(',') -split ',' | Where-Object { $_ -notmatch '^([01]?\d|2[0-3]):[0-5]\d$' })) { Say-Wrong 'Write the times like 03:00, 15:30.'; return }
    if ($Ui.InKeep.Text -notmatch '^\d{1,4}$' -or [int]$Ui.InKeep.Text -lt 1) { Say-Wrong 'Copies are kept for a number of days, 1 or more.'; return }
    $days = @($Ui.DayRow.Children | Where-Object { $_.IsChecked } | ForEach-Object { $_.Tag })
    if (-not $days) { Say-Wrong 'Choose at least one day.'; return }
    $what = @(if ($Ui.CkFiles.IsChecked) { 'files' }; if ($Ui.CkSettings.IsChecked) { 'settings' }; if ($Ui.CkSite.IsChecked) { 'site' })
    $a = @('--at', $(if ($times) { $times.Trim(',') } else { 'daily' }), '--days', $(if ($days.Count -eq 7) { 'every' } else { $days -join ',' }), '--keep', $Ui.InKeep.Text)
    if ($p.kind -ne 'here') { $a += '--what', $(if ($what) { $what -join ',' } else { 'records' }) }
    if ($p) { $a = @('places', 'change', $p.name) + $a; if ($n -ne $p.name) { $a += '--name', $n } }
    elseif ($Ui.RbFolder.IsChecked) {
        $f = $Ui.InPlaceFolder.Text.Trim(' "'); if ($f.Length -gt 3) { $f = $f.TrimEnd('\') }
        if (-not $f -or -not (Test-Path -LiteralPath $f -PathType Container)) { Say-Wrong 'Choose a folder that exists, best on another disk.'; return }
        $a = @('places', 'add', 'folder', $n, '--path', $f) + $a
    } elseif ($Ui.RbPlaceCloud.IsChecked) { $a = @('places', 'add', 'cloud', $n) + $a
    } else {
        $v = @{ OFFSITE_ENDPOINT = $Ui.InEndpoint.Text.Trim(); OFFSITE_BUCKET = $Ui.InBucket.Text.Trim(); OFFSITE_KEY_ID = $Ui.InAccess.Text.Trim(); OFFSITE_SECRET = $Ui.InSecret.Password }
        if ($v.Values -contains '') { Say-Wrong 'Fill in all four boxes about the storage.'; return }
        if ($v.OFFSITE_ENDPOINT -notmatch '^https?://') { Say-Wrong 'The storage endpoint starts with https://'; return }
        $a = @('places', 'add', 's3', $n) + $a
    }
    Show-Log $false
    Start-Job2 $(if ($p) { "Changing $($p.name)" } else { "Adding $n and sending a first copy" }) $a $v {
        param($j)
        if ($j.Ok) { $Ui.InSecret.Clear(); Show-If $Ui.PlaceForm $false; if ($j.Args[1] -eq 'add') { $Ui.JobText.Text = 'Done. Now save the backup key file somewhere outside this computer: without it the copies cannot be opened.'; $o = $j.Lines | Where-Object { $_ -like 'LARIS Cloud also holds*' } | Select-Object -First 1; if ($o) { $Ui.JobText.Text += "`n$o" } } }
        Update-Status
    }
}
function Show-Health($j) {
    $Ui.HealthList.Children.Clear()
    for ($i = 0; $i -lt $j.Lines.Count; $i++) {
        if ($j.Lines[$i] -match '^\[(PASS|WARN|FAIL)\] (.+)$') {
            $level = $Matches[1]; $text = $Matches[2]; $fix = ''
            if ($i + 1 -lt $j.Lines.Count -and $j.Lines[$i + 1] -match '^\s+fix: (.+)$') { $fix = ConvertTo-WindowWords $Matches[1] }
            Add-Finding $Ui.HealthList $level ($text.Substring(0, 1).ToUpper() + $text.Substring(1)) $fix
        }
    }
    if (-not $Ui.HealthList.Children.Count) { Add-Finding $Ui.HealthList FAIL 'The check could not run.' $j.Error }
}
function Start-Restore([string]$file) {
    if (Ask-YesNo "Put this backup back?`n`n$file`n`nEverything entered in LARIS since then disappears. The data as it is now is saved first, so this can be undone.") {
        Start-Action 'Putting the backup back' @('restore', $file, '--confirm', 'restore')
    }
}
function Select-File([string]$filter, [string]$title) {
    $d = New-Object Microsoft.Win32.OpenFileDialog; $d.Filter = $filter; $d.Title = $title
    if ($d.ShowDialog($Window)) { $d.FileName }
}
function Select-Folder([string]$title) {
    Add-Type -AssemblyName System.Windows.Forms
    $d = New-Object Windows.Forms.FolderBrowserDialog; $d.Description = $title
    if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }
}
function Say-Wrong([string]$t) { $Ui.JobText.Text = $t; $Ui.JobText.Foreground = '#B3261E'; Show-If $Ui.JobBar $false; $Ui.LogBox.Clear(); Show-If $Ui.JobPanel $true }

# ---------------------------------------------------------------- what each control does
$Ui.BtnNext.Add_Click({ Move-Next })
$Ui.BtnBack.Add_Click({ Move-Back })
$Ui.BtnWorkBack.Add_Click({ $Window.Title = 'LARIS Enterprise'; Set-Compact $false; Show-If $Ui.JobPanel $false; Show-Panel })
$Ui.BtnDetails.Add_Click({ Show-Log ($Ui.LogBox.Visibility -ne 'Visible') })
$Ui.BtnRecheck.Add_Click({ Start-Checks })
$Ui.BtnGetDocker.Add_Click({ Start-Process 'https://www.docker.com/products/docker-desktop/' })
$Ui.BtnStartDocker.Add_Click({
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    $Ui.CheckList.Children.Clear()
    if (Test-Path $exe) { Start-Process $exe; [void]$Ui.CheckList.Children.Add((New-Text 'Docker Desktop is starting. This can take a minute or two. When it says it is running, press Check again.')) }
    else { [void]$Ui.CheckList.Children.Add((New-Text 'Docker Desktop was not found in its usual folder. Start it from the Windows Start menu, then press Check again.')) }
})
$Ui.BtnKeyFile.Add_Click({ $f = Select-File 'Licence public key|*.key;*.txt|All files|*.*' 'Licence public key'; if ($f -and (Get-Item $f).Length -lt 4096) { $Ui.InKey.Text = [IO.File]::ReadAllText($f).Trim() } })
$Ui.RbDomain.Add_Checked({ $Ui.DomainBox.IsEnabled = $true; [void]$Ui.InDomain.Focus() })
$Ui.RbLocal.Add_Checked({ $Ui.DomainBox.IsEnabled = $false })
$Ui.BtnCopyPassword.Add_Click({ [Windows.Clipboard]::SetText($Ui.OutPassword.Text); $Ui.BtnCopyPassword.Content = 'Copied' })

$Ui.NavList.Add_SelectionChanged({ param($s, $e) if ($e.Source -eq $Ui.NavList -and $Ui.NavList.SelectedItem) { Show-Page $Ui.NavList.SelectedItem.Tag; if ($Page -eq 'Home' -and $Status -and -not $Job) { Update-Status } } })
$Ui.BtnOpen.Add_Click({ Open-Laris $Status.url })
$Ui.BtnRefresh.Add_Click({ Update-Status })
$Ui.BtnStart.Add_Click({ Start-Action 'Starting LARIS' @('start') })
$Ui.BtnRestart.Add_Click({ Start-Action 'Restarting LARIS' @('restart') })
$Ui.BtnStop.Add_Click({ if (Ask-YesNo 'Stop LARIS? Nobody can use it until you press Start. Your data is kept.') { Start-Action 'Stopping LARIS' @('stop') } })
$Ui.BtnDoctor.Add_Click({ $Ui.HealthList.Children.Clear(); Show-Log $false; Start-Job2 'Health check' @('doctor') @{} { param($j) Show-Health $j; if ($Ui.HealthList.Children.Count) { Show-If $Ui.JobPanel $false } } })
# our website, not this LARIS: the guides are wanted most when this one does not run
$Ui.BtnGuides.Add_Click({ Start-Process 'https://larisniaga.com/#/support/enterprise' })
function Open-Site([string]$u) { try { Start-Process $u } catch { Say-Wrong 'Windows has no program for this. Copy the email address and write to us from your own mail.' } }
function Open-Report { Start-Process "https://larisniaga.com/#/report?app=enterprise&v=$([Uri]::EscapeDataString(($Ui.VersionText.Text -replace '^Build ', '')))" }
$Ui.BtnSignin.Add_Click({ Start-Signin }); $Ui.BtnOwnerSignin.Add_Click({ Start-Signin })
$Ui.BtnSigninStop.Add_Click({ Stop-Signin }); $Ui.BtnOwnerStop.Add_Click({ Stop-Signin })
$Ui.BtnSigninAgain.Add_Click({ Open-Site $SigninUrl }); $Ui.BtnOwnerAgain.Add_Click({ Open-Site $SigninUrl })
$Ui.InFirstLicence.Add_TextChanged({ $m = Get-KeyEmail $Ui.InFirstLicence.Text; if ($m) { $Ui.InEmail.Text = $m } })
$Ui.BtnAskLicence.Add_Click({ Open-Site 'https://larisniaga.com/#/enterprise/ask' })
$Ui.BtnMailLicence.Add_Click({
    $text = "Business:`r`nSSM number:`r`nHow many people will use LARIS:`r`nWindows or Linux:`r`nPhone number (optional):`r`n"
    Open-Site "mailto:$($Ui.OutMail.Text)?subject=$([Uri]::EscapeDataString('LARIS Enterprise licence'))&body=$([Uri]::EscapeDataString($text))"
})
$Ui.BtnAskAnother.Add_Click({ Open-Site 'https://larisniaga.com/#/enterprise/ask' })
$Ui.BtnLicence.Add_Click({
    $k = $Ui.InLicence.Text -replace '\s', ''
    if ($k -notlike 'LARIS1.*') { Say-Wrong 'Paste the whole key from our email. It starts with LARIS1.'; return }
    if (-not (Ask-YesNo "Use this key$(if ($Status.whose) { " for $($Status.whose.business)" })?`n`nLARIS then belongs to the address the key was issued to. Your records, people and settings stay.")) { return }
    Set-Licence $k @('licence')
})
function Set-Licence([string]$k, [string[]]$a) {
    $script:NewKey = $k
    Show-Log $false
    Start-Job2 'Changing the licence' $a @{ LARIS_VALUE = $k } {
        param($j)
        $k = $NewKey; $script:NewKey = ''
        if ($j.Ok) { $Ui.InLicence.Clear() }
        elseif ($j.Error -match '^this key was issued to (\S+), and no owner' -and $j.Args -notcontains '--owner' -and $Status.whose.owner) {
            if (Ask-YesNo "This key was issued to $($Matches[1]), and no owner here has that address.`n`nMake it the address of $($Status.whose.owner)? They sign in with it from now on, and get LARIS's emails there.") { Set-Licence $k @('licence', '--owner', $Status.whose.owner); return }
        }
        Update-Status
    }
}
$Ui.BtnReport.Add_Click({ Open-Report })
$Ui.BtnRailReport.Add_Click({ Open-Report })
$Ui.BtnRun.Add_Click({ Start-Typed })
$Ui.InCommand.Add_PreviewKeyDown({
    param($s, $e)
    if ($e.Key -eq 'Return') { $e.Handled = $true; Start-Typed } elseif ($e.Key -eq 'Up') { $e.Handled = $true; Step-Typed -1 } elseif ($e.Key -eq 'Down') { $e.Handled = $true; Step-Typed 1 }
})
$Ui.RbLive.Add_Checked({ Update-Live }); $Ui.RbCommands.Add_Checked({ Update-Live })
foreach ($k in 'CkAll', 'CkInfo', 'CkWarning', 'CkError') { $Ui[$k].Add_Click({ Update-Levels }) }
$Ui.LivePart.Add_SelectionChanged({ if ($Live) { Update-Live } })
$Ui.BtnConsoleCopy.Add_Click({ $t = (Get-ShownConsole).Text; if ($t) { [Windows.Clipboard]::SetText($t) } })
$Ui.BtnConsoleSave.Add_Click({
    $d = New-Object Microsoft.Win32.SaveFileDialog; $d.Filter = 'Text|*.txt'; $d.FileName = "laris-console-$(Get-Date -Format 'yyyyMMdd-HHmm').txt"
    if ($d.ShowDialog($Window)) { [IO.File]::WriteAllText($d.FileName, ((Get-ShownConsole).Text -replace "(?<!`r)`n", "`r`n")) }
})
$Ui.BtnShell.Add_Click({ Open-Shell })
$Ui.BtnBundle.Add_Click({
    Show-Log $false
    Start-Job2 'Making files for support' @('doctor', '--bundle') @{} {
        param($j)
        $z = Get-ChildItem $Root -Filter 'laris-diagnostics-*.zip' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($z) { $Ui.JobText.Foreground = '#1B2B25'; $Ui.JobText.Text = "Press Report a problem and add $($z.Name) and the log file beside it. No passwords, keys or customer data are in them."; Start-Process explorer.exe "/select,`"$($z.FullName)`"" }
    }
})
$Ui.BtnLogs.Add_Click({ Start-Action 'Recent log' @('logs', 'all') @{} $true })
$Ui.BtnUpdate.Add_Click({ $f = Select-File $(if ($Docker) { 'LARIS update|laris-*.tar.gz' } else { 'LARIS update|LARIS-Enterprise-*.exe' }) 'Choose the update file'; if ($f) { Start-Updater '' @('update', $f) $(if (-not $Docker) { 'Checking the signature', 'Unpacking the new version', 'Backing up', 'Starting the new version' }) } })
$Ui.BtnNetCheck.Add_Click({ Show-Log $false; Start-Job2 'Checking for updates' @('update', '--check') @{} { param($j) if ($j.Ok) { Show-If $Ui.JobPanel $false }; Update-Status } })
$Ui.BtnNetInstall.Add_Click({ if (Ask-YesNo "Download and install version $($Status.newest)?`n`nYour data is backed up first. People cannot use LARIS for about a minute at the end. Then LARIS Enterprise opens again by itself.") { Start-NetUpdate } })
function Save-AutoTime { $t = $Ui.InAutoAt.Text.Trim(); if ($t -notmatch '^([01]?[0-9]|2[0-3]):[0-5][0-9]$') { $Ui.CkAuto.IsChecked = $Ui.BtnAutoAt.IsVisible; Say-Wrong 'Use a time from 00:00 to 23:59, for example 03:30.'; return }; Start-Action 'Saving your choice' @('update', '--auto', $t) }
$Ui.CkAuto.Add_Click({ if ($Ui.CkAuto.IsChecked) { Save-AutoTime } else { Start-Action 'Saving your choice' @('update', '--auto', 'off') } })
$Ui.BtnAutoAt.Add_Click({ Save-AutoTime })
$Ui.BtnSecurity.Add_Click({ if (Ask-YesNo 'Install the security update now? LARIS restarts at the end, and people cannot use it for about a minute.') { Start-Action 'Security update' @('security') } })
$Ui.BtnRollback.Add_Click({
    $a = @('rollback'); $q = "Roll back to version $($Status.previous)?"
    if ($Ui.CkWithData.IsChecked) { $a += '--with-data'; $q += "`n`nEverything entered in LARIS since the update disappears." }
    if (Ask-YesNo $q) { Start-Action 'Rolling back to the previous version' $a }
})
$Ui.BtnBackup.Add_Click({ Start-Action 'Backing up' @('backup') })
$Ui.DumpList.Add_SelectionChanged({ $Ui.BtnRestore.IsEnabled = [bool]$Ui.DumpList.SelectedItem })
$Ui.BtnRestore.Add_Click({ if ($Ui.DumpList.SelectedItem) { Start-Restore $Ui.DumpList.SelectedItem.Tag } })
$Ui.BtnRestoreFile.Add_Click({ $f = Select-File 'LARIS backup|*.sql.gz' 'Choose a backup'; if ($f) { Start-Restore $f } })
$Ui.BtnUsagePlaces.Add_Click({ Open-Page 'Backups' }); $Ui.BtnUsageAgain.Add_Click({ Update-Usage })
$Ui.PlaceList.Add_SelectionChanged({ Update-PlaceButtons })
$Ui.BtnPlaceAdd.Add_Click({ Show-PlaceForm $null })
$Ui.BtnPlaceChange.Add_Click({ Show-PlaceForm $Ui.PlaceList.SelectedItem.Tag })
$Ui.BtnPlaceCancel.Add_Click({ Show-If $Ui.PlaceForm $false; [void]$Ui.PlaceList.Focus() })
$Ui.RbFolder.Add_Checked({ Update-PlaceKind }); $Ui.RbStorage.Add_Checked({ Update-PlaceKind }); $Ui.RbPlaceCloud.Add_Checked({ Update-PlaceKind })
$Ui.BtnPlaceFolder.Add_Click({ $f = Select-Folder 'The folder for the copies, best on another disk'; if ($f) { $Ui.InPlaceFolder.Text = $f } })
$Ui.BtnPlaceSave.Add_Click({ Save-Place })
$Ui.BtnPlaceUp.Add_Click({ $n = $Ui.PlaceList.SelectedItem.Tag.name; Start-Action "Moving $n up" @('places', 'change', $n, '--move', 'up') })
$Ui.BtnPlaceRun.Add_Click({ $n = $Ui.PlaceList.SelectedItem.Tag.name; Start-Action "Copying to $n" @('places', 'run', $n) })
$Ui.BtnPlaceTest.Add_Click({ $n = $Ui.PlaceList.SelectedItem.Tag.name; Start-Action "Testing the newest copy in $n, without touching your data" @('places', 'test', $n) })
$Ui.BtnPlaceGet.Add_Click({ $n = $Ui.PlaceList.SelectedItem.Tag.name; Start-Action "Fetching the newest copy from $n. After that it is in the list below" @('places', 'get', $n) })
$Ui.BtnPlaceOff.Add_Click({ $p = $Ui.PlaceList.SelectedItem.Tag; Start-Action "$(if ($p.on) { 'Pausing' } else { 'Starting' }) copies to $($p.name)" @('places', 'change', $p.name, $(if ($p.on) { '--off' } else { '--on' })) })
$Ui.BtnPlaceRemove.Add_Click({ $n = $Ui.PlaceList.SelectedItem.Tag.name; if (Ask-YesNo "Stop sending copies to $($n)?`n`nThe copies that are there stay until you delete them yourself.") { Start-Action "Removing $n from the list" @('places', 'remove', $n) } })
$Ui.BtnShowKey.Add_Click({ Start-Process explorer.exe "/select,`"$(Join-Path $Root 'backup-config\backup.key')`"" })
$Ui.BtnDomain.Add_Click({
    $d = $Ui.SetDomain.Text.Trim()
    if ($d -and $d -notmatch '^[A-Za-z0-9]([A-Za-z0-9-]*\.)+[A-Za-z0-9-]*[A-Za-z0-9]$') { Say-Wrong 'Enter the web address like laris.yourcompany.com, with no https:// and no slash.'; return }
    Start-Action 'Changing the web address' @('domain', $(if ($d) { $d } else { 'none' }))
})
$Ui.BtnAnywhere.Add_Click({
    $n = $Ui.InAnywhere.Text.Trim().ToLower()
    if ($n -notmatch '^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$') { Say-Wrong 'Use 3 to 40 letters, digits and dashes for the name, like kedai-ali.'; return }
    if (Ask-YesNo "Let people open this server from anywhere at the address $($n)?`n`nLARIS restarts, and people cannot use it for about a minute.") { Start-Action 'Opening the way in from anywhere' @('anywhere', $n) }
})
$Ui.BtnAnywhereOff.Add_Click({ if (Ask-YesNo "Close https://$($Status.anywhere)?`n`nNobody can reach LARIS from outside any more, and links you sent to customers stop working. The address becomes free for others.") { Start-Action 'Closing the way in from anywhere' @('anywhere', 'off') } })
$Ui.BtnSiteOn.Add_Click({ if (Ask-YesNo 'Open LARIS with a home page of your own?`n`nLARIS restarts, and people cannot use it for about a minute.'.Replace('`n', "`n")) { Start-Action 'Turning on your home page' @('site', 'on') } })
$Ui.BtnSiteChoose.Add_Click({ $f = Select-Folder 'The folder with your index.html or index.php'; if ($f) { Start-Action 'Turning on your home page' @('site', 'on', $f) } })
$Ui.BtnSiteSee.Add_Click({ Start-Process 'http://127.0.0.1:5000/site/' })
$Ui.BtnSiteFolder.Add_Click({ if (Test-Path -LiteralPath $Status.site -PathType Container) { Start-Process explorer.exe "`"$($Status.site)`"" } else { Say-Wrong 'That folder is gone. Choose another one.' } })
$Ui.BtnSiteOff.Add_Click({ if (Ask-YesNo 'Show the sign-in page first again? Your files stay where they are.') { Start-Action 'Turning off your home page' @('site', 'off') } })
$Ui.BtnSitePhp.Add_Click({
    if ($Status.php) { Start-Action 'Turning off PHP' @('site', 'php', 'off') }
    elseif ($Docker) { if (Ask-YesNo 'Build LARIS with PHP? This takes a few minutes.') { Start-Action 'Building LARIS with PHP' @('site', 'php', 'on') } }
    else { $f = Select-File 'PHP|php-cgi.exe' 'Choose php-cgi.exe in the folder of PHP'; if ($f) { Start-Action 'Turning on PHP' @('site', 'php', $f) } }
})
$Ui.ChatShop.Add_SelectionChanged({ Show-Shop })
$Ui.BtnLimits.Add_Click({ Save-Limits })
$Ui.AlertKind.Add_SelectionChanged({ Show-AlertKind }); Show-AlertKind
$Ui.BtnAlertAdd.Add_Click({ Add-Alert })
$Ui.BtnAlertTest.Add_Click({ Start-Limits 'Sending a test' @('test') })
$Ui.BtnTgConnect.Add_Click({ Connect-Tg })
$Ui.BtnBotFather.Add_Click({ Open-Site 'https://t.me/BotFather' })
$Ui.BtnTgNew.Add_Click({ Start-TgNew }); $Ui.BtnTgStop.Add_Click({ Stop-TgNew }); $Ui.BtnTgAgain.Add_Click({ Open-Site $TgUrl })
$Ui.BtnTgToken.Add_Click({ Show-If $Ui.TgForm $true; Show-If $Ui.BtnTgToken $false; [void]$Ui.InTgToken.Focus() })
$Ui.BtnTgOpen.Add_Click({ Open-Site "https://t.me/$($Bots[$Ui.TgPick.SelectedIndex].username)" })
$Ui.BtnTgOff.Add_Click({ $b = $Bots[$Ui.TgPick.SelectedIndex].username; if (Ask-YesNo "Disconnect @$b`?`n`nCustomers who write to it get no answer, and its token is deleted from this computer.") { Start-Chat 'Disconnecting the bot' @('telegram', 'off', '--bot', $b) } })
$Ui.BtnWaConnect.Add_Click({ Connect-Wa })
$Ui.BtnMeta.Add_Click({ Open-Site 'https://developers.facebook.com/apps' })
$Ui.BtnWaAddress.Add_Click({ $Ui.NavList.SelectedItem = @($Ui.NavList.Items | Where-Object { $_.Tag -eq 'Settings' })[0]; $Ui.CardAnywhere.IsExpanded = $true; $Ui.InAnywhere.BringIntoView() })
$Ui.BtnWaLook.Add_Click({ Update-Status })
$Ui.BtnWaOff.Add_Click({ if (Ask-YesNo "Disconnect WhatsApp?`n`nCustomers who write to this number get no answer from LARIS, and its token is deleted from this computer. Your account at Meta stays.") { Start-Chat 'Disconnecting WhatsApp' @('whatsapp', 'off') } })
$Ui.BtnAiCloud.Add_Click({ Start-Action 'Turning on AI through LARIS Cloud' @('ai', 'cloud') })
$Ui.AiList.Add_SelectionChanged({ Update-AiButtons }); $Ui.AiPreset.Add_SelectionChanged({ Set-AiPreset })
$Ui.BtnAiAdd.Add_Click({ Show-AiForm $null })
$Ui.CkControl.Add_Click({ Start-Action 'Saving your choice' @('aitools', $(if ($Ui.CkControl.IsChecked) { 'on' } else { 'off' })) })
$Ui.ControlList.Add_SelectionChanged({ Update-ControlButtons }); $Ui.ControlPreset.Add_SelectionChanged({ if ($Ui.ControlPreset.SelectedItem) { Set-ControlChoices $Control.sets.($Ui.ControlPreset.SelectedItem.Tag) } })
$Ui.BtnControlOn.Add_Click({ Start-Action 'Turning on AI control' @('aitools', 'on') })
$Ui.BtnControlAdd.Add_Click({ Show-ControlForm $null }); $Ui.BtnControlChange.Add_Click({ Show-ControlForm $Ui.ControlList.SelectedItem.Tag })
$Ui.BtnControlSave.Add_Click({ Save-Control }); $Ui.BtnControlCancel.Add_Click({ Show-If $Ui.ControlForm $false; [void]$Ui.BtnControlAdd.Focus() })
$Ui.BtnControlPause.Add_Click({ $x = $Ui.ControlList.SelectedItem.Tag; Start-Action "$(if ($x.paused) { 'Starting' } else { 'Pausing' }) $($x.name)" @('aitools', 'change', $x.name, $(if ($x.paused) { '--resume' } else { '--pause' })) })
$Ui.BtnControlKey.Add_Click({ $n = $Ui.ControlList.SelectedItem.Tag.name; if (Ask-YesNo "Make a new key for ${n}?`n`nThe old key stops at once, so paste the new one into the AI tool afterwards.") { Start-Control "Making a new key for $n" @('aitools', 'change', $n, '--new-key') } })
$Ui.BtnControlRemove.Add_Click({ $n = $Ui.ControlList.SelectedItem.Tag.name; if (Ask-YesNo "Remove ${n}?`n`nIts key stops at once. What it did stays in the list below.") { Start-Action "Removing $n" @('aitools', 'remove', $n) } })
$Ui.BtnControlCopy.Add_Click({ [Windows.Clipboard]::SetText($script:ControlLine); $Ui.BtnControlCopy.Content = 'Copied' }); $Ui.BtnControlKeyDone.Add_Click({ $Ui.ControlKey.Clear(); $script:ControlLine = ''; Show-If $Ui.ControlKeyBox $false })
$Ui.BtnRecordsTools.Add_Click({ if ($Status.url) { Start-Process "$($Status.url)/#/api-access" } }); $Ui.BtnRecordsAi.Add_Click({ if ($Status.url) { Start-Process "$($Status.url)/#/ai-settings" } })
$Ui.BtnAiChange.Add_Click({ Show-AiForm $Ui.AiList.SelectedItem.Tag })
$Ui.BtnAiCancel.Add_Click({ $Ui.InAiKey.Clear(); Show-If $Ui.AiForm $false; [void]$Ui.BtnAiAdd.Focus() })
$Ui.BtnAiModels.Add_Click({ Find-AiModels })
$Ui.BtnAiSave.Add_Click({ Save-Ai })
$Ui.BtnAiTestAll.Add_Click({ Start-Action 'Asking every service something small' @('ai', 'test') @{} $true })
$Ui.BtnAiTest.Add_Click({ $n = $Ui.AiList.SelectedItem.Tag.name; Start-Action "Asking $n something small" @('ai', 'test', $n) @{} $true })
$Ui.BtnAiUp.Add_Click({ $n = $Ui.AiList.SelectedItem.Tag.name; Start-Action "Moving $n up" @('ai', 'change', $n, '--move', 'up') })
$Ui.BtnAiOff.Add_Click({ $x = $Ui.AiList.SelectedItem.Tag; Start-Action "$(if ($x.on) { 'Pausing' } else { 'Starting' }) $($x.name)" @('ai', 'change', $x.name, $(if ($x.on) { '--off' } else { '--on' })) })
$Ui.BtnAiRemove.Add_Click({ $n = $Ui.AiList.SelectedItem.Tag.name; if (Ask-YesNo "Take $n out of the list?`n`nIts key is deleted from this computer.") { Start-Action "Removing $n" @('ai', 'remove', $n) } })
$Ui.BtnPeople.Add_Click({ Start-Action 'Names in LARIS' @('reset-owner', '--list') @{} $true })
$Ui.BtnReset.Add_Click({
    $who = $Ui.InResetUser.Text.Trim(); $as = $Ui.InResetSignin.Text.Trim(); $pw = $Ui.InResetPassword.Password
    if (-not $who -or -not $as) { Say-Wrong "Enter the person's name and the user name to sign in with."; return }
    if ($pw.Length -lt 10) { Say-Wrong 'The new password needs 10 characters or more.'; return }
    if (Ask-YesNo "Set a new password for ${who}? They are signed out everywhere.") { $Ui.InResetPassword.Clear(); Start-Action 'Setting a new password' @('reset-owner') @{ LARIS_USER = $who; LARIS_SIGNIN = $as; LARIS_NEW_PASSWORD = $pw } }
})
$Ui.BtnDevices.Add_Click({ Start-Action 'Devices that may sign in' @('devices') @{} $true })
$Ui.BtnDeviceYes.Add_Click({
    $k = $Ui.InDevice.Text.Trim().ToLower()
    if ($k -notmatch '^[0-9a-f][0-9a-f-]{3,35}$') { Say-Wrong 'Enter the code in front of the device. Show devices lists them.'; return }
    $Ui.InDevice.Clear(); Start-Action "Approving device $k" @('devices', 'approve', $k) @{} $true
})
$Ui.BtnDevicesOff.Add_Click({ if (Ask-YesNo 'Let any device sign in again? The right password is then enough. The list of devices stays.') { Start-Action 'Letting any device sign in' @('devices', 'off') @{} $true } })
$Ui.BtnSet.Add_Click({
    $n = $Ui.InSetName.Text.Trim().ToUpper(); $v = $Ui.InSetValue.Text.Trim()
    if ($n -notmatch '^[A-Z][A-Z0-9_]*$' -or -not $v) { Say-Wrong 'Enter a setting name (letters, digits and underscores) and a value.'; return }
    $Ui.InSetValue.Clear(); Start-Action "Saving $n" @('config', 'set', $n) @{ LARIS_VALUE = $v }
})
$Ui.BtnUnset.Add_Click({
    $n = $Ui.InSetName.Text.Trim().ToUpper()
    if ($n -notmatch '^[A-Z][A-Z0-9_]*$') { Say-Wrong 'Enter the name of the setting to remove.'; return }
    if ($n -in 'POSTGRES_PASSWORD', 'SECRET_KEY', 'LARIS_APP_PASSWORD', 'LICENSE_PUBLIC_KEY') { Say-Wrong "$n cannot be removed: LARIS does not start without it."; return }
    if (Ask-YesNo "Remove the setting ${n}?") { Start-Action "Removing $n" @('config', 'unset', $n) }
})
$Ui.BtnStartup.Add_Click({ Start-Action 'Saving when LARIS starts' @('startup', $(if ($Ui.RbStartBoot.IsChecked) { 'boot' } elseif ($Ui.RbStartOff.IsChecked) { 'off' } else { 'signin' })) })
$Ui.BtnDoneStart.Add_Click({ Start-Job2 'Starting with the computer' @('startup', 'boot') @{} { param($j) $Ui.DoneStartText.Text = if ($j.Ok) { 'Done: LARIS starts with this computer and keeps running when you sign out.' } else { $j.Error }; Show-If $Ui.BtnDoneStart (-not $j.Ok) } })
$Ui.BtnChannel.Add_Click({
    if ($Ui.RbNightly.IsChecked) { if (Ask-YesNo "Get new versions first?`n`nThey can have faults that nobody has seen yet. Your data is backed up before every update, and going back to the release stays possible.") { Start-Action 'Changing to Nightly' @('channel', 'nightly') } else { $Ui.RbRelease.IsChecked = $true } }
    else { Start-Action 'Changing to Release' @('channel', 'release') }
})
$Ui.BtnBackNow.Add_Click({
    $to = "$($Status.release)"
    if (Ask-YesNo "Go back to the release $to now?`n`nYour data is backed up and copied into a new database for $to. What only the Nightly version knows stays behind in the backup, and you are told what it was. People cannot use LARIS for a few minutes.") {
        Start-Updater $to @('channel', 'release', '--now') @("Downloading version $to", 'Checking the signature', "Unpacking version $to", 'Backing up', "Copying your data for version $to", "Starting version $to")
    }
})
$Ui.CkPathNow.Add_Click({ Start-Action 'Saving your choice' @('path', $(if ($Ui.CkPathNow.IsChecked) { 'on' } else { 'off' })) })
$Ui.BtnListSettings.Add_Click({ Start-Action 'All settings' @('config', 'list') @{} $true })
$Ui.BtnRepair.Add_Click({ if (Ask-YesNo 'Repair LARIS now? People cannot use it for a few minutes.') { Start-Action 'Repairing LARIS' @('repair') @{} $true } })
$Ui.BtnRepairFile.Add_Click({
    $d = New-Object Microsoft.Win32.OpenFileDialog
    $d.Title = "Choose LARIS-Enterprise-$($Status.version).exe"; $d.Filter = 'LARIS Enterprise|LARIS-Enterprise-*.exe'
    if ($d.ShowDialog($Window)) { Start-Action 'Repairing LARIS' @('repair', $d.FileName) @{} $true }
})
$Ui.InWord.Add_TextChanged({ $Ui.BtnRemove.IsEnabled = $Ui.InWord.Text.Trim() -eq 'uninstall' })
$Ui.BtnRemove.Add_Click({
    $a = @('uninstall', '--confirm', 'uninstall'); if ($Ui.RbKeep.IsChecked) { $a += '--keep-data' }
    if ($Ui.RbWipe.IsChecked -and -not (Ask-YesNo 'Delete the LARIS database on this computer for good?')) { return }
    $Ui.InWord.Clear()
    Start-Action 'Uninstalling LARIS' $a @{} $true
})
$Window.Add_Closing({
    param($s, $e)
    if ($Job -and -not $Job.Quiet -and -not (Ask-YesNo "$($Job.Title) is still going on. Closing this window stops it halfway.`n`nClose anyway?")) { $e.Cancel = $true; return }
    if ($Job) { try { $Job.Process.Kill() } catch { } }
    Stop-Live
})
$Window.Dispatcher.Add_UnhandledException({ param($s, $e) $e.Handled = $true; Say-Wrong "Something went wrong in this window: $($e.Exception.Message)" })

# ---------------------------------------------------------------- start
function Start-Window {
    $v = Join-Path $Code 'VERSION'
    if (Test-Path $v) { $Ui.VersionText.Text = "Build $((Get-Content $v -TotalCount 1).Trim())" }
    Show-If $Ui.SecurityBox $Docker; Show-If $Ui.NetBox (-not $Docker); Show-If $Ui.CardChannel (-not $Docker); Show-If $Ui.NavControl (-not $Docker); Show-If $Ui.BtnRepairFile (-not $Docker)
    if ($Docker) { $Ui.RepairText.Text = "For when LARIS does not start or behaves oddly. The LARIS images are built again from scratch and their containers are made new, the database's indexes are refreshed, and LARIS starts again. This takes about 10 minutes. Your data and settings are kept, and backed up on the way." }
    # the Docker edition updates from a file
    if (-not $Ui.LivePart.Items.Count) {
        foreach ($p in @(@('app', 'LARIS'), @('db', 'Database'), @('backup', 'Backups'), @($(if ($Docker) { 'caddy' } else { 'https' }), 'HTTPS'), @('anywhere', 'From anywhere'), $(if (-not $Docker) { , @('update', 'Updates') }), @('all', 'Everything') | Where-Object { $_ })) { $i = New-Object Windows.Controls.ComboBoxItem; $i.Tag = $p[0]; $i.Content = $p[1]; [void]$Ui.LivePart.Items.Add($i) }
        $Ui.LivePart.SelectedIndex = 0
        if (Test-Path $LevelFile) { $kept = [IO.File]::ReadAllText($LevelFile).Trim() -split ','; if ($kept -notcontains 'ALL') { $Ui.CkAll.IsChecked = $false; foreach ($k in 'Info', 'Warning', 'Error') { $Ui["Ck$k"].IsChecked = $kept -contains $k } } }
        elseif (-not $Ui.CkError.IsChecked) { $Ui.CkWarning.IsChecked = $true; $Ui.CkError.IsChecked = $true }  # what most people look for, once Everything is off
    }
    if ($Docker) {
        $Ui.CheckText.Text = 'Your own server: your data, your address and your backups stay with you. This edition runs in Docker Desktop. Setup takes about 10 minutes, most of it downloading. First, a look at this computer.'
        $Ui.UpdateText.Text = 'Keep the two files we send (.tar.gz and .tar.gz.sig) in the same folder. A file that is damaged or not from us is refused.'
        $Ui.NextText.Text = $Ui.NextText.Text -replace '(?s)3\. .*$', '3. In Docker Desktop, under Settings, General, turn on "Start Docker Desktop when you sign in", so LARIS comes back after a restart.'
    }
    Show-If $Ui.KeyBox (-not $KeyShipped)
    Show-If $Ui.StartBox (-not $Docker); Show-If $Ui.DoneStart (-not $Docker)
    if ($Docker) { $Ui.StartText.Text = 'LARIS starts when Docker Desktop does. In Docker Desktop, Settings, General, turn on "Start Docker Desktop when you sign in". If LARIS ends or hangs, it is started again within minutes, and Overview shows it.' }
    if (Test-Path (Join-Path $Root '.installed')) { Show-Panel; if ($env:LARIS_SAY) { $Ui.JobText.Text = $env:LARIS_SAY; $Ui.JobText.Foreground = '#00563F'; Show-If $Ui.JobBar $false; Show-If $Ui.BtnDetails $false; $Ui.JobLine.Text = "$env:LARIS_MORE"; Show-If $Ui.JobLine ([bool]$env:LARIS_MORE); Show-If $Ui.JobPanel $true; $env:LARIS_SAY = ''; $env:LARIS_MORE = '' } } else { Show-Page 'Check'; Start-Checks }
}
if ($env:LARIS_PS_SOURCE_ONLY -eq '1') { return }
if ($env:OS -ne 'Windows_NT') { throw 'This window needs Windows.' }
Set-Location $env:USERPROFILE  # not inside the LARIS folder: Windows does not let a program's current folder be removed
$Window.Add_ContentRendered({ [void]$Window.Activate() })
# the same names as in setup.iss and setup-docker.iss; .Setup has no shortcut, so the grey icon shows
try { [void](Set-AppId "LARIS.Enterprise$(if ($Docker) { '.Docker' })$(if (-not (Test-Path (Join-Path $Root '.installed'))) { '.Setup' })") } catch { }
Start-Window
[void]$Window.ShowDialog()
