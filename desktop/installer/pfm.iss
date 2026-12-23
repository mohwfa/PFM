; ملف تثبيت «المدير المالي الشخصي» — يُبنى تلقائياً بأداة Inno Setup في GitHub Actions
; يُثبَّت للمستخدم الحالي فقط (دون صلاحيات المدير)، وبيانات المستخدم محفوظة خارج مجلد البرنامج
; فلا يحذفها إلغاء التثبيت.

#define AppName "المدير المالي الشخصي"
#define AppExe "PersonalFinance.exe"
#ifndef AppVersion
  #define AppVersion "1.0"
#endif

[Setup]
AppId={{050AB25B-C974-4431-A9F0-03042FCA45C9}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=PFM
AppPublisherURL=https://github.com/mohwfa/PFM
AppSupportURL=https://github.com/mohwfa/PFM
AppUpdatesURL=https://github.com/mohwfa/PFM/releases
DefaultDirName={autopf}\PersonalFinance
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=PFM-Setup
SetupIconFile=..\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
CloseApplications=yes
RestartApplications=no

[Languages]
#ifdef ARABIC
Name: "arabic"; MessagesFile: "Arabic.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\app\PersonalFinance\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\دليل_البدء_السريع.pdf"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "PersonalFinance.App"
Name: "{autoprograms}\دليل البدء السريع — {#AppName}"; Filename: "{app}\دليل_البدء_السريع.pdf"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "PersonalFinance.App"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; التحديث التلقائي من داخل البرنامج: تثبيت صامت ثم إعادة فتحه إن طُلب ذلك بـ /RELAUNCH=1
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: ShouldRelaunch

[Code]
function ShouldRelaunch: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:RELAUNCH|0}') = '1');
end;

{ في التحديث الصامت: ننتظر حتى يُغلق البرنامج نفسه (حتى 30 ثانية) قبل استبدال ملفاته }
function InitializeSetup: Boolean;
var
  I: Integer;
begin
  I := 0;
  while WizardSilent and CheckForMutexes('PersonalFinanceAppMutex') and (I < 60) do
  begin
    Sleep(500);
    I := I + 1;
  end;
  Result := True;
end;
