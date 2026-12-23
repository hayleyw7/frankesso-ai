#define ModelName "Qwen3-4B-Q4_K_M.gguf"
#define ModelURL "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf"
#define ModelHash "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
#define ModelSize 2497280256

[Setup]
AppId={{0BCB2484-9DF9-47F5-8EDA-F355B63E75F5}
AppName=Frankesso
AppVersion=2.1.0
AppPublisher=Frankesso
DefaultDirName={localappdata}\Programs\Frankesso
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.10240
DisableProgramGroupPage=yes
Uninstallable=yes
CreateUninstallRegKey=yes
UninstallDisplayName=Frankesso
UninstallDisplayIcon={app}\assets\frankesso.ico
SetupIconFile=..\assets\frankesso.ico
AppMutex=Local\FrankessoDesktop
OutputDir=..\dist
#ifdef OnlineSetup
OutputBaseFilename=Frankesso-2.1.0-Windows-x64-Online-Setup
#else
OutputBaseFilename=Frankesso-2.1.0-Windows-x64-Setup
#endif
Compression=lzma2
SolidCompression=yes
#ifdef OnlineSetup
DiskSpanning=no
#else
DiskSpanning=yes
DiskSliceSize=1000000000
#endif
WizardStyle=modern

[Files]
Source: "build\payload\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef OnlineSetup
Source: "{tmp}\{#ModelName}"; DestDir: "{app}\models"; ExternalSize: {#ModelSize}; Hash: "{#ModelHash}"; Flags: external ignoreversion
#else
Source: "build\models\{#ModelName}"; DestDir: "{app}\models"; Flags: ignoreversion nocompression
#endif

[Icons]
Name: "{userprograms}\Frankesso"; Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s -B ""{app}\agent\desktop.py"" --installed"; WorkingDir: "{app}"; IconFilename: "{app}\assets\frankesso.ico"; AppUserModelID: "Frankesso.Desktop"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s -B ""{app}\agent\desktop.py"" --installed"; WorkingDir: "{app}"; Description: "Open Frankesso"; Flags: nowait postinstall skipifsilent

[InstallDelete]
Type: files; Name: "{app}\agent\web_search.py"

[UninstallDelete]
Type: files; Name: "{localappdata}\FrankessoDesktop\models\Qwen3-4B-Q4_K_M.gguf"
Type: files; Name: "{localappdata}\FrankessoDesktop\models\qwen-download-*.part"
Type: files; Name: "{localappdata}\FrankessoDesktop\models\qwen-import-*.part"
Type: dirifempty; Name: "{localappdata}\FrankessoDesktop\models"
Type: dirifempty; Name: "{localappdata}\FrankessoDesktop"

#ifdef OnlineSetup
[Code]
var
  ModelDownload: TDownloadWizardPage;

procedure InitializeWizard;
begin
  ModelDownload := CreateDownloadPage(
    'Downloading the offline model',
    'Setup needs internet once to download and verify the 2.5 GB model. Frankesso works offline after setup.',
    nil);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  ModelDownload.Clear;
  ModelDownload.Add('{#ModelURL}', '{#ModelName}', '{#ModelHash}');
  if not WizardSilent then
    ModelDownload.Show;
  try
    try
      ModelDownload.Download;
    except
      Log('Model download failed: ' + GetExceptionMessage);
      Result := 'Setup could not download or verify the offline model. Check your internet connection and available space, then run Setup again.';
    end;
  finally
    if not WizardSilent then
      ModelDownload.Hide;
  end;
end;
#endif
