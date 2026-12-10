; The Jetsons installer for a Windows PC. Build it with tools\install\build.cmd.
;
; It is small on purpose: it puts down the starter (Jetsons.cmd), the updater (update.ps1) and the
; shortcuts. The first start downloads the game, Python and Godot, and every start after that picks up
; the newest version from GitHub. So this installer only needs rebuilding when these few files change.

; Inno Setup 6.7.0 - 6.7.3 hand Windows' RedirectionGuard down to what Setup starts, and the game could
; then not read its add-ons folder, which is a junction. 6.7.4 fixed it; before 6.7.0 there was no guard.
#if (Ver >= EncodeVer(6, 7, 0)) && (Ver < EncodeVer(6, 7, 4))
  #error Build with Inno Setup 6.7.4 or later, or one before 6.7.0
#endif

[Setup]
AppId={{6F1C2A7E-3B54-4D0A-9E61-7A2C5D8B4F10}
AppName=Jetsons Pinball
AppVersion=1.0
AppPublisher=homebrew-pinball
AppPublisherURL=https://davidvanderburgh.github.io/homebrew-pinball/
DefaultDirName={localappdata}\JetsonsPinball
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\build\installer
OutputBaseFilename=Jetsons-Pinball-Setup
SetupIconFile=..\..\machines\jetsons\art\icon.ico
UninstallDisplayIcon={app}\icon.ico
UninstallDisplayName=Jetsons Pinball
WizardStyle=modern
Compression=lzma2
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Put a shortcut on the desktop"

[Files]
Source: "Jetsons.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "update.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\machines\jetsons\art\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Jetsons Pinball"; Filename: "{cmd}"; Parameters: "/c ""{app}\Jetsons.cmd"""; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"
Name: "{autodesktop}\Jetsons Pinball"; Filename: "{cmd}"; Parameters: "/c ""{app}\Jetsons.cmd"""; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{cmd}"; Parameters: "/c ""{app}\Jetsons.cmd"""; WorkingDir: "{app}"; Description: "Download the game and start it (a few minutes the first time)"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
