; RIFKI Windows Setup — Google Gemini API .env formu
#define MyAppName "RIFKI"
#define MyAppVersion "2.9.0"
#define MyAppPublisher "RIFKI"
#define MyAppExeName "RIFKI.exe"


[Setup]
AppId={{8F3C2A91-6B4E-4D1A-9C7F-2A91B4E6D1A9}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\RIFKI
DefaultGroupName=RIFKI
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=RIFKI-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
SetupLogging=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\assets\rifki.ico
VersionInfoVersion=2.9.0.0
VersionInfoProductName=RIFKI

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; GroupDescription: "Ek görevler:"; Flags: unchecked

[Files]
; Ana uygulama (PyInstaller onedir) — .env ASLA paketlenmez / ezilmez
Source: "..\dist\RIFKI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: ".env,logs\*,*.log"
; Masaüstü / Start menü ikonu için ayrı .ico
Source: "..\assets\rifki.ico"; DestDir: "{app}"; Flags: ignoreversion
; Kurulum yardımcısı
Source: "scripts\write_env.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\rifki.ico"
Name: "{group}\RIFKI kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\rifki.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "RIFKI'yi şimdi aç"; Flags: nowait postinstall skipifsilent

[Code]
var
  SettingsPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  { --- Google Gemini API anahtarı / model --- }
  SettingsPage := CreateInputQueryPage(wpWelcome,
    'Google Gemini API Ayarları',
    'RIFKI doğrudan Google Gemini API ile çalışır',
    'Ücretsiz API anahtarınızı https://aistudio.google.com/apikey adresinden alıp yapıştırın. .env dosyası otomatik yazılır.');
  SettingsPage.Add('GEMINI_API_KEY:', False);
  SettingsPage.Add('Model (varsayılan önerilir):', False);
  SettingsPage.Values[1] := 'gemini-3.8-flash';
end;

function EnvAlreadyConfigured: Boolean;
var
  Dir, EnvFile: String;
  Lines: TArrayOfString;
  I: Integer;
  Line, Val: String;
begin
  Result := False;
  try
    Dir := WizardForm.DirEdit.Text;
  except
    Dir := '';
  end;
  if Trim(Dir) = '' then
    Dir := ExpandConstant('{autopf}\RIFKI');
  EnvFile := AddBackslash(Dir) + '.env';
  if not FileExists(EnvFile) then
    Exit;
  if LoadStringsFromFile(EnvFile, Lines) then
  begin
    for I := 0 to GetArrayLength(Lines) - 1 do
    begin
      Line := Trim(Lines[I]);
      if Pos('GEMINI_API_KEY=', Line) = 1 then
      begin
        Val := Trim(Copy(Line, Length('GEMINI_API_KEY=') + 1, Length(Line)));
        if (Val <> '') and (Pos('AIzaSyXXXX', Val) <> 1) then
        begin
          Result := True;
          Exit;
        end;
      end;
    end;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  { Güncellemede geçerli GEMINI_API_KEY varsa anahtar sayfasını atla }
  if Assigned(SettingsPage) and (PageID = SettingsPage.ID) and EnvAlreadyConfigured then
    Result := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = SettingsPage.ID then
  begin
    { İlk kurulumda anahtar zorunlu; güncellemede geçerli GEMINI_API_KEY varsa boş geçilebilir }
    if (Trim(SettingsPage.Values[0]) = '') and (not EnvAlreadyConfigured) then
    begin
      MsgBox('Gemini API anahtarı boş olamaz. https://aistudio.google.com/apikey adresinden aldığınız anahtarı yapıştırın.',
        mbError, MB_OK);
      Result := False;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Key, Model, Ps: String;
begin
  if CurStep = ssPostInstall then
  begin
    { Sessiz güncellemede form boş kalır — mevcut .env korunur }
    Key := '';
    Model := '';
    if Assigned(SettingsPage) then
    begin
      Key := SettingsPage.Values[0];
      Model := SettingsPage.Values[1];
    end;
    if Trim(Model) = '' then
      Model := 'gemini-3.8-flash';
    Ps :=
      '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\write_env.ps1') + '"' +
      ' -AppDir "' + ExpandConstant('{app}') + '"' +
      ' -ApiKey "' + Key + '"' +
      ' -Model "' + Model + '"';
    Exec('powershell.exe', Ps, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;
