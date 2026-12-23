; Installer for Image Search Workbench. Built with Inno Setup 6, by
; tools\buildInstaller.py, which first builds dist\ImageSearchWorkbench\ - the
; app as a folder, not the one-file exe - and passes the version in from the
; app; the default below is only what running ISCC by hand would use.
;
; Why an installer, when ImageSearchWorkbench.exe already runs on its own: a
; single file has no Start menu entry, no line in Settings > Apps to remove it
; by, and unpacks itself to a temp folder on every launch. The one-file exe
; stays on the release for anyone who prefers it.
;
; Per-user by design: installing needs no administrator rights.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define AppName "Image Search Workbench"
#define Publisher "Charette AI Group, LLC"
#define RepoUrl "https://github.com/Charette-AI-Group/imageSearchWorkbench"
#define ExeName "ImageSearchWorkbench.exe"
#define BundleDir "..\dist\ImageSearchWorkbench"

[Setup]
; Fixed for the life of the application: this is what lets an upgrade replace
; an install rather than sit beside it, and what the uninstaller is found by.
; Never regenerate it.
AppId={{E07270EF-536F-43F1-84FB-9447AFFAC6DB}
AppName={#AppName}
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
AppPublisher={#Publisher}
AppPublisherURL={#RepoUrl}
AppSupportURL={#RepoUrl}/issues
AppUpdatesURL={#RepoUrl}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
SetupIconFile=..\src\imageSearchWorkbench\resources\imageSearchWorkbench.ico
UninstallDisplayIcon={app}\{#ExeName}
UninstallDisplayName={#AppName}
OutputDir=..\dist
OutputBaseFilename=ImageSearchWorkbenchSetup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; With PrivilegesRequired=lowest, {autopf} is the user's own programs folder
; rather than C:\Program Files, and Windows asks for no permission.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Windows 10 1809, the oldest that Qt 6 supports.
MinVersion=10.0.17763
; Shown on the first page, so the licence is read before anything is written.
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[InstallDelete]
; An upgrade starts from an empty folder, so no library of the older version
; stays behind to be loaded with the newer one's.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#ExeName}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Description: "Start {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; The app only. The settings (APPDATA) and the AI model and image index
; (LOCALAPPDATA) are kept: a reinstall is the commonest reason to uninstall,
; and indexing a large collection again takes hours. The manual says where
; they are, for anyone who wants the room back.
Type: filesandordirs; Name: "{app}\_internal"

[Code]
{ A running copy holds its own files open, so replacing them mid-upgrade
  fails. Ask first, in words that name the application. The main window's
  title is exactly the application's name (appConfig.windowTitle).

  SuppressibleMsgBox, not MsgBox: a plain MsgBox still appears under
  /SUPPRESSMSGBOXES and would hang a silent install. Silently, the answer is
  No - stop cleanly rather than fail halfway on a file in use. }
function InitializeSetup(): Boolean;
begin
  Result := True;
  if FindWindowByWindowName('{#AppName}') <> 0 then
    Result := SuppressibleMsgBox(
      '{#AppName} appears to be running.' + #13#10#13#10 +
      'Close it before continuing, or setup cannot replace its files.' + #13#10#13#10 +
      'Continue anyway?',
      mbConfirmation, MB_YESNO, IDNO) = IDYES;
end;
