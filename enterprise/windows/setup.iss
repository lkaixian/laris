; LARIS-Enterprise-<version>.exe: the one file a customer gets. Everything is inside: LARIS, Python, PostgreSQL, Tesseract, Caddy, rclone.
;   first time      asks for the folder (%LOCALAPPDATA%\LARIS Enterprise unless you choose another), unpacks to versions\<version> in it and opens the setup window (laris-gui.ps1)
;   again           opens the control panel at once
;   a newer one     unpacks beside the running version; the window then backs up and changes over (enterprise/win.py switch)
;   /unpack=1      only unpacks, for `laris repair`: no Start menu entry, nothing for Windows to uninstall
; No administrator rights are needed. Built by enterprise/windows/build.ps1:  iscc /DStage=<folder> /DVersion=2026.0.0.ALPHA setup.iss
#ifndef Stage
  #error Pass /DStage=<folder made by build.ps1>
#endif
#ifndef Version
  #error Pass /DVersion=<version>
#endif
; Windows wants four numbers: ALPHA is 0, BETA 1, RC 2
#define Numbers StringChange(StringChange(StringChange(Version, ".ALPHA", ".0"), ".BETA", ".1"), ".RC", ".2")
#ifndef Pack
  #define Pack "lzma2/max"
#endif
; through conhost: with Windows Terminal as the default terminal, a hidden PowerShell would leave an empty window in the taskbar
#define Host "{sys}\conhost.exe"
; single quotes, so the doubled ones reach [Icons] and [Run] still doubled
#define Open '{sys}\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File ""{app}\open.ps1""'

[Setup]
AppId={{2F6C1E0A-6E0D-4D3C-8F55-0C7A9B1E4D72}
AppName=LARIS Enterprise
AppVersion={#Version}
AppVerName=LARIS Enterprise
VersionInfoVersion={#Numbers}
VersionInfoTextVersion={#Version}
VersionInfoProductTextVersion={#Version}
UninstallDisplayName=LARIS Enterprise
UninstallDisplayIcon={app}\laris.ico
; where it was before: Setup knows that itself while LARIS is installed, and from this value when it was uninstalled with the data kept
DefaultDirName={reg:HKCU\Software\LARIS Enterprise,Folder|{localappdata}\LARIS Enterprise}
AllowNetworkDrive=no
AllowUNCPath=no
DisableWelcomePage=yes
DisableDirPage=auto
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
Uninstallable=not OnlyUnpack
; grey, so the file you download is not taken for the program it installs
SetupIconFile={#Stage}\enterprise\windows\laris-setup.ico
WizardStyle=modern
Compression={#Pack}
LZMAUseSeparateProcess=yes
SolidCompression=yes
OutputBaseFilename=LARIS-Enterprise-{#Version}

[Messages]
SetupAppTitle=LARIS Enterprise
SetupWindowTitle=LARIS Enterprise
WizardInstalling=Unpacking LARIS
InstallingLabel=This takes a minute. The file being unpacked is shown below. The LARIS window opens by itself afterwards.

#include "folder.iss"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}\versions\{#Version}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Stage}\enterprise\windows\laris.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\enterprise\windows\open.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\enterprise\windows\laris.cmd"; DestDir: "{app}"; Flags: ignoreversion
; which version runs: only the first installation decides it here, afterwards the change-over in win.py does
Source: "{#Stage}\VERSION"; DestDir: "{app}"; DestName: "current"; Flags: onlyifdoesntexist

[Icons]
Name: "{autoprograms}\LARIS Enterprise"; Filename: "{#Host}"; Parameters: "{#Open}"; WorkingDir: "{userdocs}"; IconFilename: "{app}\laris.ico"; AppUserModelID: "LARIS.Enterprise"; Comment: "Set up and look after your own LARIS server"; Check: not OnlyUnpack

[Run]
Filename: "{#Host}"; Parameters: "{#Open} -Version {#Version}"; WorkingDir: "{userdocs}"; Flags: nowait skipifsilent

[UninstallDelete]
; never .env, pgdata, backups or backup-config: those are the customer's
Type: filesandordirs; Name: "{app}\versions"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\run"
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\updates"
Type: filesandordirs; Name: "{app}\repair"
Type: files; Name: "{app}\laris-diagnostics-*"
Type: dirifempty; Name: "{app}\downloads"
Type: dirifempty; Name: "{app}"

[Code]
function OnlyUnpack(): Boolean;
begin
  Result := ExpandConstant('{param:unpack|0}') = '1';
end;

function Here(Name: String): String;
begin
  Result := ExpandConstant('{reg:HKCU\Software\LARIS Enterprise,Folder|{localappdata}\LARIS Enterprise}\') + Name;
end;

function RunsNow(): String;
var
  S: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(Here('current'), S) then Result := Trim(String(S));
end;

// 2026.0.0.ALPHA, then .BETA, then .RC, then 2026.0.0 itself
function Rank(V: String; var Packed: Int64): Boolean;
begin
  if StringChange(V, '.ALPHA', '.0') + StringChange(V, '.BETA', '.1') + StringChange(V, '.RC', '.2') = 0 then V := V + '.3';
  Result := StrToVersion(V, Packed);
end;

function InitializeSetup(): Boolean;
var
  Mine, Theirs: Int64;
  Code: Integer;
  Ready: Boolean;
begin
  Result := True;
  if WizardSilent() then exit;
  // unpacked before (and its heart is still there: otherwise it is unpacked again), or older than the version that runs: there is nothing to unpack, so just open the window
  Ready := FileExists(Here('versions\{#Version}\unpacked')) and FileExists(Here('versions\{#Version}\runtime\python.exe')) and FileExists(Here('versions\{#Version}\enterprise\win.py'));
  if (not Ready) and FileExists(Here('.installed')) and Rank('{#Version}', Mine) and Rank(RunsNow(), Theirs) then
    Ready := ComparePackedVersion(Mine, Theirs) < 0;
  if Ready and FileExists(Here('open.ps1')) then begin
    if Exec(ExpandConstant('{#Host}'), ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe') + ' -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "' + Here('open.ps1') + '" -Version {#Version}',
      ExpandConstant('{userdocs}'), SW_SHOWNORMAL, ewNoWait, Code) then Result := False;
  end;
end;

// Once the folder is known, every page is switched off, but Setup still stops at one and waits for a click. The decision is made, so press the button for the person.
// Welcome comes by even though it is switched off, and the press lands on the page after it: so not while the folder is still to be chosen.
procedure CurPageChanged(Page: Integer);
begin
  if (Page = wpReady) or ((Page = wpWelcome) and IsOurs(WizardDirValue())) then PostMessage(WizardForm.NextButton.Handle, $BD11 { CN_COMMAND, clicked }, 0, 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not OnlyUnpack() then Result := PrepareFolder(ExpandConstant('{app}'));
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if Step <> ssPostInstall then exit;
  SaveStringToFile(ExpandConstant('{app}\versions\{#Version}\unpacked'), '{#Version}', False);
  if not OnlyUnpack() then RegWriteStringValue(HKCU, 'Software\LARIS Enterprise', 'Folder', ExpandConstant('{app}'));
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if (Step = usPostUninstall) and not FileExists(ExpandConstant('{app}\.env')) then RegDeleteKeyIncludingSubkeys(HKCU, 'Software\LARIS Enterprise');
end;

procedure OffPath();
var
  Code: Integer;
begin
  Exec(ExpandConstant('{cmd}'), '/c ""' + ExpandConstant('{app}\laris.cmd') + '" path off"', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function InitializeUninstall(): Boolean;
var
  Answer, Code: Integer;
  Args: String;
begin
  Result := True;
  if not FileExists(ExpandConstant('{app}\.env')) then begin OffPath(); exit; end;  // never set up, or already removed in the window
  Answer := SuppressibleMsgBox('Keep the LARIS database, backups and settings on this computer?' + #13#10#13#10 +
    'Yes: LARIS stops, and installing it again later brings everything back.' + #13#10 +
    'No: the database is deleted for good. A last backup is saved in your user folder first.', mbConfirmation, MB_YESNOCANCEL, IDYES);
  if Answer = IDCANCEL then begin Result := False; exit; end;
  Args := '/c ""' + ExpandConstant('{app}\laris.cmd') + '" uninstall --confirm uninstall';
  if Answer = IDYES then Args := Args + ' --keep-data';
  if not Exec(ExpandConstant('{cmd}'), Args + '"', '', SW_HIDE, ewWaitUntilTerminated, Code) then Code := 1;
  if Code <> 0 then begin
    SuppressibleMsgBox('LARIS could not be stopped, so nothing was uninstalled and your data is safe. Restart the computer and try again.', mbError, MB_OK, IDOK);
    Result := False;
  end else OffPath();
end;
