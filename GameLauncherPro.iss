[Setup]
AppName=GameLauncherPro
AppVersion=1.0
DefaultDirName={autopf}\GameLauncherPro
DefaultGroupName=GameLauncherPro
OutputDir=dist
OutputBaseFilename=GameLauncherPro_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
SetupIconFile=C:\game-launcher\app.ico

[Files]
Source: "C:\game-launcher\dist\GameLauncherPro.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\GameLauncherPro"; Filename: "{app}\GameLauncherPro.exe"
Name: "{autodesktop}\GameLauncherPro"; Filename: "{app}\GameLauncherPro.exe"

[Run]
Filename: "{app}\GameLauncherPro.exe"; Description: "Launch GameLauncherPro"; Flags: nowait postinstall skipifsilent