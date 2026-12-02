#define MyAppName "ComicBox"
#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
  #define MyAppVersion "0.3.14"
#endif
#define MyAppPublisher "ComicBox"
#define MyAppExeName "ComicBox.exe"

[Setup]
AppId={{D9B9A5A1-7F2E-4E9E-A8D2-3C2A4E8B1F01}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\ComicBox
DefaultGroupName=ComicBox
OutputDir=..\dist
OutputBaseFilename=ComicBox-Setup
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=yes
ChangesAssociations=yes
UninstallDisplayIcon={app}\ComicBox.exe
SetupIconFile=..\assets\comicbox.ico

[Files]
Source: "..\dist\ComicBox.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\ComicBoxReader\*"; DestDir: "{app}\ComicBoxReader"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\comicbox.ico"; DestDir: "{app}\assets"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\ComicBox"; Filename: "{app}\ComicBox.exe"; IconFilename: "{app}\assets\comicbox.ico"
Name: "{autodesktop}\ComicBox"; Filename: "{app}\ComicBox.exe"; IconFilename: "{app}\assets\comicbox.ico"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式："
Name: "cbzassoc"; Description: "将 CBZ 文件关联到 ComicBox（双击直接阅读）"; GroupDescription: "文件关联："
Name: "cbxassoc"; Description: "将 CBX 文件关联到 ComicBox（双击直接阅读）"; GroupDescription: "文件关联："
Name: "webpassoc"; Description: "将 WEBP 图片关联到 ComicBox Reader（双击阅读）"; GroupDescription: "文件关联："

[Registry]
; Register ComicBox as an available CBZ/CBX handler. Optional tasks make them the defaults.
Root: HKCR; Subkey: ".cbz\OpenWithProgids"; ValueType: string; ValueName: "ComicBox.CBZ"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCR; Subkey: "ComicBox.CBZ"; ValueType: string; ValueName: ""; ValueData: "ComicBox CBZ 漫画"; Flags: uninsdeletekey
Root: HKCR; Subkey: "ComicBox.CBZ\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\ComicBox.exe,0"
Root: HKCR; Subkey: "ComicBox.CBZ\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ComicBoxReader\ComicBoxReader.exe"" ""%1"""
Root: HKCR; Subkey: ".cbz"; ValueType: string; ValueName: ""; ValueData: "ComicBox.CBZ"; Tasks: cbzassoc; Flags: uninsdeletevalue

; CBX native archive association
Root: HKCR; Subkey: ".cbx\OpenWithProgids"; ValueType: string; ValueName: "ComicBox.CBX"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCR; Subkey: "ComicBox.CBX"; ValueType: string; ValueName: ""; ValueData: "ComicBox CBX 漫画"; Flags: uninsdeletekey
Root: HKCR; Subkey: "ComicBox.CBX\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\ComicBox.exe,0"
Root: HKCR; Subkey: "ComicBox.CBX\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ComicBoxReader\ComicBoxReader.exe"" ""%1"""
Root: HKCR; Subkey: ".cbx"; ValueType: string; ValueName: ""; ValueData: "ComicBox.CBX"; Tasks: cbxassoc; Flags: uninsdeletevalue


; WEBP standalone image association (optional)
Root: HKCR; Subkey: ".webp\OpenWithProgids"; ValueType: string; ValueName: "ComicBox.WEBP"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCR; Subkey: "ComicBox.WEBP"; ValueType: string; ValueName: ""; ValueData: "ComicBox WEBP 图片"; Flags: uninsdeletekey
Root: HKCR; Subkey: "ComicBox.WEBP\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\assets\comicbox.ico,0"
Root: HKCR; Subkey: "ComicBox.WEBP\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ComicBoxReader\ComicBoxReader.exe"" ""%1"""
Root: HKCR; Subkey: ".webp"; ValueType: string; ValueName: ""; ValueData: "ComicBox.WEBP"; Tasks: webpassoc; Flags: uninsdeletevalue

[Run]
Filename: "{app}\ComicBox.exe"; Description: "启动 ComicBox"; Flags: postinstall nowait skipifsilent
