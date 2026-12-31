; Which folder LARIS may live in, for both setup programs. It holds the database and the passwords, not only the program:
; a drive inside this computer, that can keep files private, that this Windows account may write to, and nothing else in the folder.
[Messages]
WizardSelectDir=Where LARIS goes
SelectDirDesc=The program, your data and the daily backups are kept together in this folder.
SelectDirLabel3=Keep this folder, unless another drive in this computer has more room.
SelectDirBrowseLabel=No administrator is needed here. Program Files works too: Windows then asks an administrator once, now, and LARIS can still update itself.

[Code]
const
  CannotWrite = 'Your Windows account may not write in this folder. Choose another one, like the one that was filled in.';

function GetDriveType(Root: String): Cardinal; external 'GetDriveTypeW@kernel32.dll stdcall';
function GetVolumeInformation(Root: String; Name, NameSize, Serial, Longest: Cardinal; var Flags: Cardinal; Kind, KindSize: Cardinal): Boolean; external 'GetVolumeInformationW@kernel32.dll stdcall';

function IsOurs(Folder: String): Boolean;
begin
  Result := FileExists(Folder + '\current') or FileExists(Folder + '\VERSION') or FileExists(Folder + '\.env') or FileExists(Folder + '\pgdata\PG_VERSION');
end;

// Anything but what LARIS itself leaves behind when it is removed for good: the backups and the business's own home page
function OtherFile(Folder: String): String;
var
  F: TFindRec;
begin
  Result := '';
  if FindFirst(Folder + '\*', F) then
    try
      repeat
        if Pos('|' + Lowercase(F.Name) + '|', '|.|..|backups|backup-config|site|downloads|caddy|unins000.exe|unins000.dat|unins000.msg|') = 0 then Result := F.Name;
      until (Result <> '') or not FindNext(F);
    finally
      FindClose(F);
    end;
end;

function IsSynced(Folder: String): Boolean;
begin
  Folder := Lowercase(Folder) + '\';
  Result := (Pos('\onedrive', Folder) > 0) or (Pos('\dropbox', Folder) > 0) or (Pos('\google drive', Folder) > 0) or (Pos('\icloud', Folder) > 0);
end;

// '' when LARIS may live there, otherwise what is wrong with it, for the person
function FolderProblem(Folder: String): String;
var
  Root: String;
  Flags: Cardinal;
  New: Boolean;
begin
  Result := '';
  if IsOurs(Folder) then exit;
  Root := AddBackslash(ExtractFileDrive(Folder));
  Flags := 0;
  if GetDriveType(Root) <> 3 then
    Result := 'Choose a folder on a drive inside this computer. A database on a network drive or a USB stick gets damaged when the connection drops.'
  else if (not GetVolumeInformation(Root, 0, 0, 0, 0, Flags, 0, 0)) or ((Flags and 8) = 0) then
    Result := 'This drive cannot keep files private from other people who use this computer. Choose one that is formatted as NTFS.'
  else if IsSynced(Folder) then
    Result := 'This folder is copied to the internet all the time, which damages a database that is in use. Choose a folder outside OneDrive, Dropbox and the like. LARIS has its own backups.'
  else if Length(Folder) > 100 then
    Result := 'This folder name is too long for Windows. Choose a shorter one, like D:\LARIS Enterprise.'
  else if OtherFile(Folder) <> '' then
    Result := 'There are other files in this folder, for example ' + OtherFile(Folder) + '. Choose an empty or a new one: removing LARIS later must not touch anything else.'
  else begin
    New := not DirExists(Folder);
    if not (ForceDirectories(Folder) and SaveStringToFile(Folder + '\.try', 'x', False) and DeleteFile(Folder + '\.try')) then
      Result := CannotWrite;
    if New then RemoveDir(Folder);
  end;
end;

// Only this Windows account, Windows itself and administrators
function OnlyOurs(Folder: String): String;
begin
  Result := '"' + Folder + '" /inheritance:r /grant:r "' + GetEnv('USERDOMAIN') + '\' + GetUserNameString() + ':(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" /q';
end;

function InProgramFiles(Folder: String): Boolean;
begin
  Folder := Lowercase(Folder);
  Result := (Pos(Lowercase(ExpandConstant('{commonpf64}\')), Folder) = 1) or (Pos(Lowercase(ExpandConstant('{commonpf32}\')), Folder) = 1);
end;

// In Program Files only an administrator may make a folder. This one folder then belongs to this Windows account, so updates need no administrator any more. % would be read by the command window
procedure AskAdministrator(Folder: String);
var
  Code: Integer;
begin
  if Pos('%', Folder) > 0 then exit;
  if MsgBox('Windows protects Program Files, so an administrator has to allow this folder once:' + #13#10 + Folder + #13#10#13#10 +
    'Only your Windows account and administrators can open it afterwards. Go on?', mbConfirmation, MB_YESNO) <> IDYES then exit;
  ShellExec('runas', ExpandConstant('{sys}\cmd.exe'), '/d /c "(if not exist "' + Folder + '" mkdir "' + Folder + '") && "' + ExpandConstant('{sys}\icacls.exe') + '" ' + OnlyOurs(Folder) + '"',
    '', SW_HIDE, ewWaitUntilTerminated, Code);  // refused or failed: the folder is tried again after this, and that says so
end;

// Outside the user's own folder, Windows lets everybody who uses the computer read and change what is in it
function MakePrivate(Folder: String): Boolean;
var
  Code: Integer;
begin
  Result := True;
  if IsOurs(Folder) or (Pos(Lowercase(ExpandConstant('{localappdata}\')), Lowercase(Folder)) = 1) then exit;
  Result := ForceDirectories(Folder) and Exec(ExpandConstant('{sys}\icacls.exe'), OnlyOurs(Folder), '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function PrepareFolder(Folder: String): String;
begin
  Result := FolderProblem(Folder);
  if (Result = '') and not MakePrivate(Folder) then Result := 'Windows did not let LARIS make this folder private. Choose another one.';
end;

function NextButtonClick(Page: Integer): Boolean;
var
  Why, Folder: String;
begin
  Result := True;
  if (Page <> wpSelectDir) or WizardSilent() then exit;  // a silent setup is checked in PrepareToInstall
  Folder := RemoveBackslashUnlessRoot(WizardDirValue());
  Why := FolderProblem(Folder);
  if (Why = CannotWrite) and InProgramFiles(Folder) then begin
    AskAdministrator(Folder);
    Why := FolderProblem(Folder);
  end;
  Result := Why = '';
  if not Result then MsgBox(Why, mbError, MB_OK);
end;
