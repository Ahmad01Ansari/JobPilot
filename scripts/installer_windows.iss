; ==============================================================================
; JobPilot Desktop - Per-User Windows Installer (Inno Setup 6)
; Installs to %LOCALAPPDATA%\Programs\JobPilot (no UAC admin prompt required)
; Supports silent background updates via /VERYSILENT /CLOSEAPPLICATIONS /RESTARTAPPLICATIONS
; ==============================================================================

#ifndef AppVersion
  #define AppVersion "0.4.9-beta"
#endif

[Setup]
AppId={{8E9B2D3A-4C1F-4A92-9B81-7F6E5D4C3B2A}
AppName=JobPilot
AppVersion={#AppVersion}
AppVerName=JobPilot v{#AppVersion}
AppPublisher=Fayvion AI
VersionInfoCompany=Fayvion AI
VersionInfoProductName=JobPilot by Fayvion AI
AppPublisherURL=https://github.com/Ahmad01Ansari/JobPilot
AppSupportURL=https://github.com/Ahmad01Ansari/JobPilot/issues
DefaultDirName={localappdata}\Programs\JobPilot
DefaultGroupName=JobPilot
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=JobPilot-Setup-v{#AppVersion}-windows-x64
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\app\ui\assets\brand\jobpilot.ico
UninstallDisplayIcon={app}\JobPilot.exe
UninstallDisplayName=JobPilot Desktop
CloseApplications=yes
CloseApplicationsFilter=JobPilot.exe
RestartApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\JobPilot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\JobPilot"; Filename: "{app}\JobPilot.exe"; IconFilename: "{app}\JobPilot.exe"
Name: "{group}\Uninstall JobPilot"; Filename: "{uninstallexe}"
Name: "{autodesktop}\JobPilot"; Filename: "{app}\JobPilot.exe"; IconFilename: "{app}\JobPilot.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\JobPilot.exe"; Description: "{cm:LaunchProgram,JobPilot}"; Flags: nowait postinstall skipifsilent
