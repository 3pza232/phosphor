; Inno Setup 7. 安装源来自 stage_product 的独立清单。只卸载 Inno 登记的文件。
[Setup]
AppId={code:ProductId}
AppName=PHOSPHOR
AppVersion={#Version}
VersionInfoVersion={#Version}.0
AppPublisher=PHOSPHOR
SetupArchitecture=x64
ArchitecturesAllowed=x64compatible
PrivilegesRequired=lowest
DefaultDirName={code:InstallDir}
DisableDirPage=no
UsePreviousAppDir=no
UsePreviousGroup=no
UsePreviousTasks=not IsTest
UsePreviousLanguage=no
DisableProgramGroupPage=yes
DefaultGroupName=PHOSPHOR
CreateUninstallRegKey=not IsTest
ChangesEnvironment=not IsTest
UninstallDisplayIcon={app}\shell\phosphor-shell.exe
SetupIconFile=..\..\package\theme\icon\phosphor-shell.ico
WizardStyle=modern dynamic
OutputBaseFilename=PHOSPHOR-Setup-{#Version}-x64
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
AllowCancelDuringInstall=yes

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "zhTW"; MessagesFile: "compiler:Languages\ChineseTraditional.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
zh.AddPath=将开发命令加入当前用户的 PATH（新终端生效）
zhTW.AddPath=將開發命令加入目前使用者的 PATH（新終端生效）
en.AddPath=Add developer commands to your PATH for new terminals
zh.Move=已检测到现有安装。请在原目录升级或修复。更换位置请先卸载，个人数据和项目会保留。
zhTW.Move=已偵測到現有安裝。請在原目錄更新或修復。變更位置請先解除安裝，個人資料和專案會保留。
en.Move=Upgrade or repair in the existing folder. To relocate, uninstall first. Projects and personal data will be preserved.
zh.Conflict=安装路径与现有文件或个人数据冲突。请选择空目录。
zhTW.Conflict=安裝路徑與現有檔案或個人資料衝突。請選擇空目錄。
en.Conflict=Existing files or user data conflict with this location. Please select an empty folder.

[Tasks]
Name: "desktop"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "addpath"; Description: "{cm:AddPath}"; Flags: unchecked

[Files]
Source: "{#Stage}\MANIFEST.txt"; DestName: "payload.txt"; Flags: dontcopy
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
Source: "{#Stage}\cli\phosphor-mcp.exe"; DestDir: "{code:DataDir}\bin"; Flags: ignoreversion
; 预置 Unicode BOM，确保 Windows INI API 可处理任意用户名。
Source: "{#Seed}"; DestDir: "{code:DataDir}\bin"; DestName: "install.ini"; Flags: onlyifdoesntexist

[INI]
Filename: "{code:DataDir}\bin\install.ini"; Section: "PHOSPHOR"; Key: "Home"; String: "{app}"
Filename: "{code:DataDir}\bin\install.ini"; Section: "PHOSPHOR"; Key: "SDK"; String: "{app}\sdk"
Filename: "{code:DataDir}\bin\install.ini"; Section: "PHOSPHOR"; Key: "Version"; String: "{#Version}"

[Icons]
Name: "{code:MenuDir}\PHOSPHOR Shell"; Filename: "{app}\shell\phosphor-shell.exe"; WorkingDir: "{app}\shell"
Name: "{code:MenuDir}\PHOSPHOR Editor"; Filename: "{app}\editor\phosphor-editor.exe"; WorkingDir: "{app}\editor"
Name: "{code:MenuDir}\PHOSPHOR Docs"; Filename: "{app}\docs"
Name: "{code:DesktopDir}\PHOSPHOR Shell"; Filename: "{app}\shell\phosphor-shell.exe"; Tasks: desktop
Name: "{code:DesktopDir}\PHOSPHOR Editor"; Filename: "{app}\editor\phosphor-editor.exe"; Tasks: desktop

[Run]
Filename: "{app}\shell\phosphor-shell.exe"; Description: "{cm:LaunchProgram,PHOSPHOR Shell}"; Flags: postinstall nowait skipifsilent
Filename: "{app}\editor\phosphor-editor.exe"; Description: "{cm:LaunchProgram,PHOSPHOR Editor}"; Flags: postinstall nowait skipifsilent unchecked

[Code]
function IsTest: Boolean;
begin
  Result := (GetEnv('PHOSPHOR_SETUP_TEST') = '1') and
            FileExists(GetEnv('LOCALAPPDATA') + '\.phosphor-test');
end;

function ProductId(Param: String): String;
begin
  if IsTest then Result := 'PHOSPHOR.IsolatedTest'
  else Result := 'PHOSPHOR.Desktop';
end;

function InitializeSetup: Boolean;
begin
  Result := (ExpandConstant('{param:PHOSTEST|0}') <> '1') or IsTest;
end;

function DataDir(Param: String): String;
begin
  if IsTest then Result := GetEnv('LOCALAPPDATA') + '\PHOSPHOR'
  else Result := ExpandConstant('{localappdata}\PHOSPHOR');
end;

function MenuDir(Param: String): String;
begin
  if IsTest then Result := DataDir('') + '\menu'
  else Result := ExpandConstant('{userprograms}\PHOSPHOR');
end;

function DesktopDir(Param: String): String;
begin
  if IsTest then Result := DataDir('') + '\desktop'
  else Result := ExpandConstant('{userdesktop}');
end;

function Registration: String;
begin
  Result := DataDir('') + '\bin\install.ini';
end;

function PreviousHome: String;
begin
  Result := GetIniString('PHOSPHOR', 'Home', '', Registration);
  if (Result = '') and not IsTest then
    RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\PHOSPHOR.Desktop_is1',
                        'InstallLocation', Result);
  Result := RemoveBackslashUnlessRoot(Result);
end;

function InstallDir(Param: String): String;
begin
  Result := PreviousHome;
  if Result = '' then begin
    if IsTest then Result := GetEnv('LOCALAPPDATA') + '\Programs\PHOSPHOR'
    else Result := ExpandConstant('{localappdata}\Programs\PHOSPHOR');
  end;
end;

function GetAttributes(Path: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function Redirected(Path: String): Boolean;
var
  Attr: LongWord;
begin
  Attr := GetAttributes(Path);
  Result := (Attr <> $FFFFFFFF) and ((Attr and $400) <> 0);
end;

{ 安装清单的前 77 个字符为摘要、空格和长度。旧清单仅作路径比对，不据此删除。 }
function ManagedFilesSafe(Target: String; Upgrading: Boolean): Boolean;
var
  Lines, Previous: TArrayOfString;
  Known: TStringList;
  I: Integer;
  Name, Path: String;
begin
  Result := False;
  if Redirected(RemoveBackslashUnlessRoot(Target)) or Redirected(Target + 'MANIFEST.txt') or
     Redirected(DataDir('')) or Redirected(DataDir('') + '\bin') or Redirected(Registration) or
     Redirected(DataDir('') + '\bin\phosphor-mcp.exe') then Exit;
  Known := TStringList.Create;
  try
    if Upgrading and FileExists(Target + 'MANIFEST.txt') then begin
      if not LoadStringsFromFile(Target + 'MANIFEST.txt', Previous) then Exit;
      for I := 0 to GetArrayLength(Previous) - 1 do
        if Length(Previous[I]) > 77 then Known.Add(Copy(Previous[I], 78, MaxInt));
    end;
    ExtractTemporaryFile('payload.txt');
    if not LoadStringsFromFile(ExpandConstant('{tmp}\payload.txt'), Lines) then Exit;
    for I := 0 to GetArrayLength(Lines) - 1 do begin
      if Length(Lines[I]) <= 77 then Continue;
      Name := Copy(Lines[I], 78, MaxInt);
      Path := Name;
      StringChangeEx(Path, '/', '\', True);
      Path := Target + Path;
      if DirExists(Path) or (FileExists(Path) and
         (not Upgrading or ((Known.Count > 0) and (Known.IndexOf(Name) < 0)))) then Exit;
      while Length(Path) >= Length(Target) do begin
        if Redirected(Path) then Exit;
        Path := ExtractFileDir(Path);
      end;
    end;
    Result := True;
  finally
    Known.Free;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Old, Target, Data: String;
begin
  Old := PreviousHome;
  Target := AddBackslash(ExpandConstant('{app}'));
  Data := AddBackslash(DataDir(''));
  Result := '';
  if (Pos(Lowercase(Data), Lowercase(Target)) = 1) or
     (Pos(Lowercase(Target), Lowercase(Data)) = 1) then
    Result := CustomMessage('Conflict')
  else if (Old <> '') and DirExists(Old) and (CompareText(AddBackslash(Old), Target) <> 0) then
    Result := CustomMessage('Move')
  else if (CompareText(AddBackslash(Old), Target) <> 0) and
          (DirExists(Target + 'shell') or DirExists(Target + 'sdk') or
           DirExists(Target + 'cli') or DirExists(Target + 'editor') or
           FileExists(Target + 'version.json') or FileExists(Target + 'MANIFEST.txt')) then
    Result := CustomMessage('Conflict')
  else if not ManagedFilesSafe(Target, CompareText(AddBackslash(Old), Target) = 0) then
    Result := CustomMessage('Conflict');
end;

{ 仅在 Setup 自己添加过完整目录项时才移除。隔离验收用文件模拟用户 PATH。 }
procedure UpdatePath(Enable: Boolean);
var
  P, Entry, Owned, Needle, NewValue, Store: String;
  I, Start: Integer;
begin
  Store := DataDir('') + '\test.ini';
  if IsTest then P := GetIniString('Test', 'Path', '', Store)
  else if not RegQueryStringValue(HKCU, 'Environment', 'Path', P) then begin
    if RegValueExists(HKCU, 'Environment', 'Path') then Exit;
    P := '';
  end;
  Entry := ExpandConstant('{app}\cli');
  Owned := GetIniString('PHOSPHOR', 'AddedPath', '', Registration);
  Needle := P + ';';
  I := 0;
  Start := 1;
  while Start <= Length(Needle) do begin
    I := Start;
    while (I < Length(Needle)) and (Needle[I] <> ';') do Inc(I);
    if CompareText(Copy(Needle, Start, I - Start), Entry) = 0 then Break;
    Start := I + 1;
  end;
  if Start > Length(Needle) then I := 0;
  NewValue := P;
  if Enable and (I = 0) then begin
    if NewValue <> '' then NewValue := NewValue + ';';
    NewValue := NewValue + Entry;
    Owned := Entry;
  end else if not Enable and (CompareText(Owned, Entry) = 0) then begin
    if I > 0 then begin
      if Start = 1 then NewValue := Copy(P, I + 1, Length(P))
      else NewValue := Copy(P, 1, Start - 2) + Copy(P, I, Length(P));
    end;
    Owned := '';
  end;
  if NewValue <> P then begin
    if IsTest then begin
      if not SetIniString('Test', 'Path', NewValue, Store) then RaiseException(Store);
    end else if not RegWriteExpandStringValue(HKCU, 'Environment', 'Path', NewValue) then
      RaiseException('Cannot update user PATH');
    if not SetIniString('PHOSPHOR', 'AddedPath', Owned, Registration) then RaiseException(Registration);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    UpdatePath(WizardIsTaskSelected('addpath'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usUninstall) and (CompareText(PreviousHome, ExpandConstant('{app}')) = 0) then
    UpdatePath(False);
end;
