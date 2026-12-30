[Setup]
AppId=EnricoPos.PoseIpaLoader
AppName=Pose's Ipa Loader
AppVersion=1.1
AppPublisher=EnricoPos
AppPublisherURL=https://github.com/enricopos9-cpu/PoseIpaLoader
AppSupportURL=https://github.com/enricopos9-cpu/PoseIpaLoader/issues
DefaultDirName={localappdata}\Programs\PoseIpaLoader
DefaultGroupName=Pose's Ipa Loader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=..\pose.ico
UninstallDisplayIcon={app}\window\PoseDesktop.exe
OutputBaseFilename=Pose-Ipa-Loader-Setup-1.1-x64
OutputDir=..\dist
Compression=lzma2
SolidCompression=yes
CloseApplications=no
RestartApplications=no
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[CustomMessages]
english.Fetch=Downloading and checking required packages from PyPI. Internet access is required.
italian.Fetch=Download e verifica dei componenti da PyPI. Serve una connessione a Internet.
english.Failed=Could not prepare the dependencies. Check your internet connection and available disk space.
italian.Failed=Impossibile preparare i componenti. Controlla la connessione e lo spazio disponibile.

[Files]
Source: "..\build\runtime\*"; DestDir: "{tmp}\stage\.venv\Scripts"; Flags: dontcopy
Source: "dependencies.lock"; DestDir: "{tmp}"; Flags: dontcopy
Source: "{tmp}\stage\.venv\Scripts\*"; DestDir: "{app}\.venv\Scripts"; Excludes: "pip.zip"; ExternalSize: 335544320; Flags: external recursesubdirs ignoreversion
Source: "..\build\host\*"; DestDir: "{app}\window"; Flags: ignoreversion
Source: "..\PoseStore.ipa"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\isidecli.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE*"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.py"; DestDir: "{app}"; Excludes: "test_*.py"; Flags: ignoreversion
Source: "..\*.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.css"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.svg"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\index.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\pose.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\pose.cmd"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userdesktop}\Pose's Ipa Loader"; Filename: "{app}\window\PoseDesktop.exe"; WorkingDir: "{app}"; IconFilename: "{app}\pose.ico"; AppUserModelID: "Pose.IpaLoader.Desktop"
Name: "{userprograms}\Pose's Ipa Loader"; Filename: "{app}\window\PoseDesktop.exe"; WorkingDir: "{app}"; IconFilename: "{app}\pose.ico"; AppUserModelID: "Pose.IpaLoader.Desktop"

[Run]
Filename: "{app}\window\PoseDesktop.exe"; Description: "{cm:LaunchProgram,Pose's Ipa Loader}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\__pycache__"

[Code]
var ProgressPage: TOutputMarqueeProgressWizardPage;
procedure InitializeWizard;
begin
  ProgressPage := CreateOutputMarqueeProgressPage(SetupMessage(msgWizardPreparing), CustomMessage('Fetch'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExePath, Target, Args: String;
  ResultCode: Integer;
begin
  Result := '';
  ProgressPage.Show;
  try
    ProgressPage.Animate;
    ExtractTemporaryFiles('{tmp}\stage\.venv\Scripts\*');
    ExtractTemporaryFile('dependencies.lock');
    ExePath := ExpandConstant('{tmp}\stage\.venv\Scripts\python.exe');
    Target := ExtractFileDir(ExePath) + '\Lib\site-packages';
    Args := '-B -m pip --isolated --disable-pip-version-check install --only-binary=:all: --no-input --no-compile --no-deps --require-hashes --target "' + Target + '" -r "' + ExpandConstant('{tmp}\dependencies.lock') + '"';
    if not Exec(ExePath, Args, ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
      Result := CustomMessage('Failed');
  finally
    ProgressPage.Hide;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Cmd: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU,'Software\Microsoft\Windows\CurrentVersion\Run','PoseIpaLoaderRefresh',Cmd) then
      if Pos(Lowercase(ExpandConstant('{app}\worker.py')), Lowercase(Cmd)) > 0 then
        RegDeleteValue(HKCU,'Software\Microsoft\Windows\CurrentVersion\Run','PoseIpaLoaderRefresh');
end;
