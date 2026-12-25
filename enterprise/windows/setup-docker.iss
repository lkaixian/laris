; LARIS-Enterprise-Docker-<version>.exe: the edition that runs in Docker Desktop (setup.iss makes the one that needs nothing else). Puts LARIS in your user folder, or the one you choose, makes a Start menu entry and opens the setup window (laris-gui.ps1), which does the real work.
; Built by .github/workflows/enterprise.yml:  iscc /DStage=<unpacked release> /DVersion=2026.0.0.ALPHA enterprise\windows\setup-docker.iss
; No administrator rights are needed: Docker Desktop, which runs LARIS, belongs to the signed-in user too.
#ifndef Stage
  #error Pass /DStage=<folder of an unpacked release>
#endif
#ifndef Version
  #error Pass /DVersion=<version>
#endif
#define Shell "{sys}\WindowsPowerShell\v1.0\powershell.exe"

[Setup]
; the same id is in enterprise/laris.ps1 (Set-Code), which keeps the version in "Installed apps" right after an update
AppId={{7B0E5B1C-3C0E-4B0B-9C7E-5A1B0E2D4F61}
AppName=LARIS Enterprise (Docker)
AppVersion={#Version}
AppVerName=LARIS Enterprise (Docker)
UninstallDisplayName=LARIS Enterprise (Docker)
UninstallDisplayIcon={app}\enterprise\windows\laris.ico
DefaultDirName={localappdata}\LARIS Enterprise (Docker)
AllowNetworkDrive=no
AllowUNCPath=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile={#Stage}\enterprise\windows\laris-setup.ico
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputBaseFilename=LARIS-Enterprise-Docker-{#Version}

#include "folder.iss"

[Files]
#define Dir(str D) "Source: """ + Stage + "\" + D + "\*""; DestDir: ""{app}\" + D + """; Flags: recursesubdirs createallsubdirs ignoreversion"
{#Dir("src")}
{#Dir("db")}
{#Dir("scripts")}
{#Dir("web")}
{#Dir("config")}
{#Dir("docs")}
{#Dir("knowledge")}
{#Dir("enterprise")}
Source: "{#Stage}\Dockerfile"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\docker-compose.yml"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\.dockerignore"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\VERSION"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\run.sh"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; through conhost: with Windows Terminal as the default terminal, a hidden PowerShell would leave an empty window in the taskbar
Name: "{autoprograms}\LARIS Enterprise (Docker)"; Filename: "{sys}\conhost.exe"; Parameters: "{#Shell} -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File ""{app}\enterprise\windows\laris-gui.ps1"""; WorkingDir: "{userdocs}"; IconFilename: "{app}\enterprise\windows\laris.ico"; AppUserModelID: "LARIS.Enterprise.Docker"; Comment: "Set up and look after your own LARIS server"

[Run]
Filename: "{sys}\conhost.exe"; Parameters: "{#Shell} -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File ""{app}\enterprise\windows\laris-gui.ps1"""; WorkingDir: "{userdocs}"; Description: "Set up LARIS now"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; files an update added. Never .env, backups or backup-config: those are the customer's
Type: filesandordirs; Name: "{app}\src"
Type: filesandordirs; Name: "{app}\db"
Type: filesandordirs; Name: "{app}\scripts"
Type: filesandordirs; Name: "{app}\web"
Type: filesandordirs; Name: "{app}\config"
Type: filesandordirs; Name: "{app}\docs"
Type: filesandordirs; Name: "{app}\knowledge"
Type: filesandordirs; Name: "{app}\enterprise"
Type: filesandordirs; Name: "{app}\.previous"
Type: files; Name: "{app}\laris-diagnostics-*"
Type: dirifempty; Name: "{app}\downloads"
Type: dirifempty; Name: "{app}"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  // writing over a working install would skip the backup and the way back that an update has
  if FileExists(ExpandConstant('{app}\VERSION')) and FileExists(ExpandConstant('{app}\.env')) then
    Result := 'LARIS is already installed in this folder. Open LARIS Enterprise (Docker) from the Start menu: Updates installs a new version after a backup.'
  else
    Result := PrepareFolder(ExpandConstant('{app}'));
end;

function InitializeUninstall(): Boolean;
var
  Answer, Code: Integer;
  Args: String;
begin
  Result := True;
  if not FileExists(ExpandConstant('{app}\.env')) then exit;  // never set up, or already removed in the window
  Answer := SuppressibleMsgBox('Keep the LARIS database, backups and settings on this computer?' + #13#10#13#10 +
    'Yes: LARIS stops, and installing it again later brings everything back.' + #13#10 +
    'No: the database is deleted for good. A last backup is saved in your user folder first.', mbConfirmation, MB_YESNOCANCEL, IDYES);
  if Answer = IDCANCEL then begin Result := False; exit; end;
  Args := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\enterprise\laris.ps1') + '" uninstall -Yes -ConfirmWord uninstall';
  if Answer = IDYES then Args := Args + ' -KeepData';
  if not Exec(ExpandConstant('{#Shell}'), Args, '', SW_SHOW, ewWaitUntilTerminated, Code) then Code := 1;
  if (Code <> 0) and (Answer = IDNO) then begin
    SuppressibleMsgBox('LARIS could not be removed, so nothing was uninstalled. Docker Desktop must be running to delete the database. Start it and try again.', mbError, MB_OK, IDOK);
    Result := False;
  end else if Code <> 0 then
    Result := SuppressibleMsgBox('LARIS could not be stopped, usually because Docker Desktop is not running. Your data is safe. Remove the program anyway?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
end;
