; Which folder LARIS may live in, for both setup programs. It holds the database and the passwords, not only the program:
; a drive inside this computer, that can keep files private, that this Windows account may write to, and nothing else in the folder.
[Messages]
WizardSelectDir=Where LARIS goes
SelectDirDesc=The program, your data and the daily backups are kept together in this folder.
SelectDirLabel3=Keep this folder, unless another drive in this computer has more room.
SelectDirBrowseLabel=It needs no administrator rights here, so LARIS can update itself. Program Files would, and Windows does not let a program keep its data there.

[Code]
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
      Result := 'Your Windows account may not write in this folder. Choose another one, like the one that was filled in.';
    if New then RemoveDir(Folder);
  end;
end;

// Outside the user's own folder, Windows lets everybody who uses the computer read and change what is in it
function MakePrivate(Folder: String): Boolean;
var
  Code: Integer;
begin
  Result := True;
  if IsOurs(Folder) or (Pos(Lowercase(ExpandConstant('{localappdata}\')), Lowercase(Folder)) = 1) then exit;
  Result := ForceDirectories(Folder) and Exec(ExpandConstant('{sys}\icacls.exe'), '"' + Folder + '" /inheritance:r /grant:r "' + GetEnv('USERDOMAIN') + '\' + GetUserNameString() +
    ':(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" /q', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function PrepareFolder(Folder: String): String;
begin
  Result := FolderProblem(Folder);
  if (Result = '') and not MakePrivate(Folder) then Result := 'Windows did not let LARIS make this folder private. Choose another one.';
end;

function NextButtonClick(Page: Integer): Boolean;
var
  Why: String;
begin
  Result := True;
  if (Page <> wpSelectDir) or WizardSilent() then exit;  // a silent setup is checked in PrepareToInstall
  Why := FolderProblem(RemoveBackslashUnlessRoot(WizardDirValue()));
  Result := Why = '';
  if not Result then MsgBox(Why, mbError, MB_OK);
end;
