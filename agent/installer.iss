[Setup]
AppName=WorkPulse Agent
AppVersion=2.0.0
AppPublisher=WorkPulse
DefaultDirName={autopf}\WorkPulse
DefaultGroupName=WorkPulse
OutputDir=Output
OutputBaseFilename=WorkPulseSetup
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest

[Files]
Source: "dist\WorkPulseAgent.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\WorkPulse Agent Setup"; Filename: "{app}\WorkPulseAgent.exe"

[Run]
Filename: "{app}\WorkPulseAgent.exe"; Description: "Configure and start WorkPulse tracking"; Flags: nowait postinstall skipifsilent
Filename: "schtasks.exe"; Parameters: "/Create /TN ""WorkPulseAgent"" /TR ""\""{app}\WorkPulseAgent.exe\"" --headless"" /SC ONLOGON /F"; Flags: runhidden
