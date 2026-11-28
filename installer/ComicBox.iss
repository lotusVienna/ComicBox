#define MyAppName "ComicBox"
#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
  #define MyAppVersion "0.2.4"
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
UninstallDisplayIcon={app}\ComicBox.exe
SetupIconFile=..\assets\comicbox.ico

[Files]
Source: "..\dist\ComicBox.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\ComicBox"; Filename: "{app}\ComicBox.exe"; IconFilename: "{app}\ComicBox.exe"
Name: "{autodesktop}\ComicBox"; Filename: "{app}\ComicBox.exe"; IconFilename: "{app}\ComicBox.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式："

[Run]
Filename: "{app}\ComicBox.exe"; Description: "启动 ComicBox"; Flags: postinstall nowait skipifsilent
