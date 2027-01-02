# DRAFT (docs/COMMUNITY.md): what LARIS Community could look like on Windows. It opens the real Enterprise window in blue, with sample data and the
# stand-in of tests/enterprise_gui.ps1 in place of the real tool: nothing is installed, opened or changed. Keep this file plain ASCII.
#   powershell -ExecutionPolicy Bypass -STA -File enterprise\windows\community-preview.ps1 [-Plan free|starter|standard|pro] [-Setup] [-Shots folder]
param([ValidateSet('free', 'starter', 'standard', 'pro')][string]$Plan = 'standard', [switch]$Setup, [string]$Shots = '')
$ErrorActionPreference = 'Stop'
$repo = Resolve-Path "$PSScriptRoot\..\.."
$tmp = Join-Path ([IO.Path]::GetTempPath()) "laris community $([guid]::NewGuid().ToString('N').Substring(0,8))"
$code = "$tmp\versions\2026.0.11.ALPHA"
New-Item -ItemType Directory "$code\enterprise\windows", "$code\runtime", "$tmp\backups" | Out-Null
New-Item -ItemType File "$code\runtime\python.exe" | Out-Null  # empty: it only tells the window which edition this is
if (-not $Setup) { [IO.File]::WriteAllText("$tmp\.installed", '2026.0.11.ALPHA') }

# the numbers of the plan, from the one place they live
$line = [regex]::Match([IO.File]::ReadAllText("$repo\src\license.py"), "`"$Plan`": (\{`"name`".*?\})").Groups[1].Value
$p = $line -creplace 'None', 'null' | ConvertFrom-Json
$lookups = if ($p.tools_month) { $p.tools_month } else { 2 * $p.ai_month }
$here = if ($p.seats -eq 1) { 1 } elseif ($p.seats) { [math]::Min(4, $p.seats) } else { 23 }
$people = "$here of $(if ($p.seats) { $p.seats } else { 'any number of' }) people"; if ($p.seats -eq 1) { $people = '1 person' }
$until = if ($Plan -eq 'free') { 'no end date' } else { 'until 30 Jan 2027, 30 days left' }

# the window itself: other words, and blue for green
$blue = @{ '00563F' = '12348C'; '003F2E' = '0B1B45'; '0C6B50' = '1D4ED8'; 'E3EEE9' = 'DFE8FF'; 'F1F6F3' = 'F3F6FD'; '8FBBAA' = '93ADE8'; 'D5E7DF' = 'D3DFFB'; 'C4DBD2' = 'C3D2F7'; 'C9D5CF' = 'C9D2E6'; '7A8C84' = '76829C'
    '52635C' = '4E5B75'; '1B2B25' = '141E36'; 'EEF1EF' = 'EEF1F7'; 'DDE4E0' = 'DCE3F0'; '0F1E18' = '0B1530'; 'DDEBE4' = 'DDE6FA'; '3E8E75' = '3F6BD6'; '8CBFAE' = '8FADEB'; 'B4C4BC' = 'B5C0D8' }
function Read-Blue([string]$f) { $t = [IO.File]::ReadAllText("$repo\enterprise\$f") -creplace 'Enterprise', 'Community'; foreach ($k in $blue.Keys) { $t = $t -replace "#$k", "#$($blue[$k])" }; $t }
function Edit-Once([string]$t, [string]$old, [string]$new) { if (($t.Length - $t.Replace($old, '').Length) -ne $old.Length) { throw "The window has changed, look at: $old" }; $t.Replace($old, $new) }
$x = Read-Blue 'windows\laris-gui.xaml'
$x = Edit-Once $x 'Height="700"' 'Height="760"'  # room for one more line in the menu
$x = Edit-Once $x '<ListBoxItem Tag="Owner"' '<ListBoxItem Tag="Plan" Content="Your plan"/><ListBoxItem Tag="Owner"'
$x = Edit-Once $x '<StackPanel x:Name="PageOwner"' @'
<StackPanel x:Name="PagePlan" Visibility="Collapsed">
            <TextBlock x:Name="PlanTitle" Style="{StaticResource H1}"/>
            <TextBlock Style="{StaticResource P}" Text="Counted once for your account: LARIS here and larisniaga.com together. The numbers start again every month."/>
            <Border Background="{StaticResource Soft}" Padding="18,12" CornerRadius="4" Margin="0,4,0,12"><StackPanel x:Name="PlanList"/></Border>
            <WrapPanel><Button x:Name="BtnPlan" Style="{StaticResource Main}" Content="_Change plan"/><Button x:Name="BtnPlanWeb" Content="Open _larisniaga.com"/></WrapPanel>
            <TextBlock Style="{StaticResource H2}" Text="Who helps with what"/>
            <Border Background="{StaticResource Soft}" Padding="18,12" CornerRadius="4" Margin="0,4,0,12"><Grid x:Name="HelpGrid"/></Border>
            <WrapPanel><Button x:Name="BtnTeam" Content="_Write to our team"/><Button x:Name="BtnCommunity" Content="_Ask the community"/></WrapPanel>
          </StackPanel>

          <StackPanel x:Name="PageOwner"
'@.TrimEnd()
# Community signs in with the account: no key to paste, no offline licence
$x = Edit-Once $x '<TextBlock Style="{StaticResource H2}" Text="Or paste a key"/>' '<StackPanel Visibility="Collapsed"><TextBlock Style="{StaticResource H2}" Text="Or paste a key"/>'
$x = $x -replace '(<Button x:Name="BtnAskAnother"[^>]*/></WrapPanel>)', '$1</StackPanel>'
$x = Edit-Once $x '<Expander x:Name="ByHand"' '<Expander Visibility="Collapsed" x:Name="ByHand"'
$x = Edit-Once $x '<Button x:Name="BtnRailReport"' '<TextBlock Text="Preview with sample data" Foreground="#FFFFFF" FontSize="12" Margin="4,0,0,8"/><Button x:Name="BtnRailReport"'
[IO.File]::WriteAllText("$code\enterprise\windows\laris-gui.xaml", $x)
[IO.File]::WriteAllText("$code\enterprise\windows\laris-gui.ps1", (Read-Blue 'windows\laris-gui.ps1'))
[IO.File]::WriteAllText("$code\enterprise\CHANGELOG.md", (Read-Blue 'CHANGELOG.md'))
[IO.File]::WriteAllText("$code\VERSION", '2026.0.11.ALPHA')
Copy-Item "$PSScriptRoot\*.ico" "$code\enterprise\windows"
Copy-Item "$repo\tests\fixtures\ai_control.json" $tmp

# what the tool would answer
$f = [regex]::Match([IO.File]::ReadAllText("$repo\tests\enterprise_gui.ps1"), "(?s)fake\.ps1`", @'\r?\n(.*?)\r?\n'@\)").Groups[1].Value
$f = Edit-Once $f '"name":"Licence","text":"Enterprise, until 3 Jan 2028, 739 days left. 3 of 50 people.","go":""' "`"name`":`"Plan`",`"text`":`"$($p.name), $until. $people.`",`"go`":`"Plan`""
$f = Edit-Once $f '`"plan`": `"enterprise`"' "```"plan```": ```"$($p.name)```""
$f = Edit-Once $f '"Enterprise","seats":50,"until":"2028-01-03"' "`"$($p.name)`",`"seats`":$(if ($p.seats) { $p.seats } else { 100 }),`"until`":`"2027-01-30`""
$f = Edit-Once $f '"limit":500,"warn":400,"used":500' "`"limit`":$($p.ai_month),`"warn`":$([int]($p.ai_month * .8)),`"used`":$([int]($p.ai_month * .41))"
[IO.File]::WriteAllText("$tmp\fake.ps1", $f)
foreach ($d in 24, 25) { $s = [IO.File]::Create("$tmp\backups\laris-202612$d-030000.sql.gz"); $s.SetLength(9e6); $s.Close(); (Get-Item $s.Name).LastWriteTime = "2026-12-$d 03:00" }

$env:LARIS_PS_SOURCE_ONLY = '1'; $env:LARIS_ENGINE = "$tmp\fake.ps1"; $env:LARIS_HOME = $tmp
. "$code\enterprise\windows\laris-gui.ps1"
function Start-Process { Say-Wrong 'This is a preview: the real program opens a page or a folder here.' }  # takes the place of the real command for every button

function Set-Icon([string]$file) {  # the purple of the Enterprise icon becomes blue
    $i = New-Object Windows.Media.Imaging.FormatConvertedBitmap ([Windows.Media.Imaging.BitmapFrame]::Create([Uri]"$code\enterprise\windows\$file")), ([Windows.Media.PixelFormats]::Bgra32), $null, 0
    $b = New-Object byte[] ($i.PixelWidth * $i.PixelHeight * 4); $i.CopyPixels($b, $i.PixelWidth * 4, 0)
    for ($n = 0; $n -lt $b.Length; $n += 4) { if ($b[$n] -gt $b[$n + 2]) { $r = $b[$n + 2]; $b[$n + 2] = $b[$n + 1]; $b[$n + 1] = $r } }
    $Window.Icon = [Windows.Media.Imaging.BitmapSource]::Create($i.PixelWidth, $i.PixelHeight, 96, 96, [Windows.Media.PixelFormats]::Bgra32, $null, $b, $i.PixelWidth * 4)
}
$Ui.PlanTitle.Text = "Your plan: LARIS $($p.name)"
$rows = @(@('People', $here, $p.seats, ''), @('AI messages this month', [int]($p.ai_month * .41), $p.ai_month, ''), @('Photos read this month', [int]($p.photos_month * .3), $p.photos_month, ''),
    @('Voice notes this month', [int]($p.voice_month * .1), $p.voice_month, ' minutes'), @('Lookups by your own AI tools', [int]($lookups * .22), $lookups, ''))
if ($p.quotes_month) { $rows += , @('Quotes sent this month', 7, $p.quotes_month, '') }
foreach ($r in $rows) {
    $t = if ($r[2]) { "$('{0:N0}' -f $r[1]) of $('{0:N0}' -f $r[2])$($r[3])" } else { "$($r[1]), no limit" }
    $d = New-Object Windows.Controls.DockPanel; $d.Margin = '0,7,0,3'; $v = New-Text $t '#141E36' $true; [Windows.Controls.DockPanel]::SetDock($v, 'Right'); [void]$d.Children.Add($v); [void]$d.Children.Add((New-Text $r[0])); [void]$Ui.PlanList.Children.Add($d)
    if ($r[2]) { $b = New-Object Windows.Controls.ProgressBar; $b.Height = 8; $b.Maximum = $r[2]; $b.Value = $r[1]; $b.Margin = '0,0,0,6'; $b.BorderThickness = 0; $b.Background = '#DCE3F0'; $b.Foreground = '#1D4ED8'; [Windows.Automation.AutomationProperties]::SetName($b, "$($r[0]): $t"); [void]$Ui.PlanList.Children.Add($b) }
}
$d = New-Object Windows.Controls.DockPanel; $d.Margin = '0,7,0,3'; $v = New-Text $(if ($Plan -eq 'free') { 'the newest one' } else { '180 MB of 1 GB' }) '#141E36' $true; [Windows.Controls.DockPanel]::SetDock($v, 'Right'); [void]$d.Children.Add($v); [void]$d.Children.Add((New-Text 'Encrypted backup copies online')); [void]$Ui.PlanList.Children.Add($d)
Set-Rows $Ui.HelpGrid @(@('LARIS itself', "Our team$(if ($Plan -eq 'pro') { ', and Pro is answered first' }). Quotes, customers, bills."), @('This computer', 'The community. Installing, Windows, the network.'))
foreach ($b in 'BtnPlan', 'BtnPlanWeb', 'BtnTeam', 'BtnCommunity') { $Ui[$b].Add_Click({ Start-Process }) }

function Wait-Idle { $end = (Get-Date).AddSeconds(30); do { if ((Get-Date) -gt $end) { throw "stuck in: $($Job.Title)" }; $f = New-Object Windows.Threading.DispatcherFrame; [void]$Window.Dispatcher.BeginInvoke([Windows.Threading.DispatcherPriority]::Background, [Action] { $f.Continue = $false }.GetNewClosure()); [Windows.Threading.Dispatcher]::PushFrame($f); Start-Sleep -Milliseconds 30 } while ($Job) }
function Save-Picture([string]$name) {
    Wait-Idle; $Window.UpdateLayout(); $w = $Window.Content; $rect = New-Object Windows.Rect 0, 0, $w.ActualWidth, $w.ActualHeight
    $r = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]($rect.Width * 1.5)), ([int]($rect.Height * 1.5)), 144, 144, ([Windows.Media.PixelFormats]::Pbgra32)
    $v = New-Object Windows.Media.DrawingVisual; $c = $v.RenderOpen(); $brush = New-Object Windows.Media.VisualBrush $w; $brush.ViewboxUnits = 'Absolute'; $brush.Viewbox = $rect
    $c.DrawRectangle([Windows.Media.Brushes]::White, $null, $rect); $c.DrawRectangle($brush, $null, $rect); $c.Close(); $r.Render($v)
    $e = New-Object Windows.Media.Imaging.PngBitmapEncoder; $e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($r)); $o = [IO.File]::Create((Join-Path (Resolve-Path $Shots) "$Plan-$name.png")); $e.Save($o); $o.Close()
}
try {
    if (-not $Shots) { $Window.Add_ContentRendered({ [void]$Window.Activate() }); Start-Window; [void]$Window.ShowDialog(); return }
    New-Item -ItemType Directory -Force $Shots | Out-Null
    $Window.WindowStartupLocation = 'Manual'; $Window.Left = -3000; $Window.ShowInTaskbar = $false; $Window.ShowActivated = $false; $Window.Show(); Start-Window; Wait-Idle
    if ($Setup) { Save-Picture 'setup'; Show-Page 'Licence'; Save-Picture 'setup-signin' }
    else { foreach ($i in @($Ui.NavList.Items)) { if ($i.Visibility -eq 'Visible') { $Ui.NavList.SelectedItem = $i; Save-Picture $i.Tag.ToLower() } } }
    $Window.Close()
}
finally { if ($Job) { try { $Job.Process.Kill() } catch { } }; Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
