; Inno Setup script. Build: iscc /DAppVersion=0.1.0 installer.iss
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6F0C2E52-5C1B-4B7E-9D3A-5E6A1C2B7D10}
AppName=ShroudStock
AppVersion={#AppVersion}
AppPublisher=ShroudStock
DefaultDirName={autopf}\ShroudStock
DefaultGroupName=ShroudStock
OutputDir=..\dist
OutputBaseFilename=ShroudStock-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
SetupIconFile=..\backend\shroudstock\icon\shroudstock.ico
UninstallDisplayIcon={app}\ShroudStock.exe

[Files]
Source: "dist\ShroudStock\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\ShroudStock"; Filename: "{app}\ShroudStock.exe"; IconFilename: "{app}\ShroudStock.exe"
Name: "{autodesktop}\ShroudStock"; Filename: "{app}\ShroudStock.exe"; IconFilename: "{app}\ShroudStock.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "firewall"; Description: "Allow a partner's PC on your home network to read your world (host mode)"

[Run]
; Private (home) networks only. The app answers other PCs only on /api/share/* with the share key.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""ShroudStock"" dir=in action=allow protocol=TCP localport=47120 profile=private program=""{app}\ShroudStock.exe"""; Flags: runhidden; Tasks: firewall
Filename: "{app}\ShroudStock.exe"; Description: "Start ShroudStock"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""ShroudStock"""; Flags: runhidden; RunOnceId: "fwdel"
