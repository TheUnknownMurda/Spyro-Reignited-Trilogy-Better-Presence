; Inno Setup recipe of dist\Spyro-Better-Presence-Setup.exe. tools\build_installer.py builds it: it puts the program
; and Python's official embeddable package (python.org, SHA-256 checked) in build\stage, then runs ISCC on this file.
; Modelled on FL Studio Better Presence's installer (installer\setup.iss, MIT, same author).
;
; It installs for the current user, without administrator rights, in %LOCALAPPDATA%\Programs\Spyro Better Presence,
; adds Start menu shortcuts, can start the program with Windows, and starts it at the end. Run again, it updates:
; the running copy stops first, and config.json (the settings) is kept. Nothing is written to the game.

#define AppName "Spyro Better Presence"
#define FileName "Spyro-Better-Presence"
#define Repository "https://github.com/TheUnknownMurda/Spyro-Reignited-Trilogy-Better-Presence"
#ifndef AppVersion
  #error AppVersion is missing: build with tools\build_installer.py
#endif
#ifndef Stage
  #define Stage SourcePath + "..\build\stage"
#endif
#ifndef OutputFolder
  #define OutputFolder SourcePath + "..\dist"
#endif

[Setup]
; Tells Windows it's the same program from one version to the next: never change it
AppId={{AD78F77B-8F97-40E5-8B1A-826EA27D07C9}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=TheUnknownMurda
AppPublisherURL=https://github.com/TheUnknownMurda
AppSupportURL={#Repository}/issues
AppUpdatesURL={#Repository}/releases/latest
AppCopyright=TheUnknownMurda
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableWelcomePage=no
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ShowLanguageDialog=no
WizardStyle=modern
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\python\pythonw.exe
; In the temporary folder, to understand a problem a user tells about
SetupLogging=yes
OutputDir={#OutputFolder}
OutputBaseFilename={#FileName}-Setup
Compression=lzma2/max
SolidCompression=yes
#ifdef TestBuild
; tools\build_installer.py --test: installs files only (no shortcuts, nothing in Windows' list of apps)
Uninstallable=no
#endif

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
fr.WelcomeLabel2=Cet assistant va installer [name/ver] sur votre ordinateur.%n%nVotre profil Discord montrera où vous en êtes dans Spyro Reignited Trilogy : le niveau, les gemmes, les dragons, les vies… en direct. Le jeu est seulement lu : rien n'y est modifié.
en.WelcomeLabel2=This will install [name/ver] on your computer.%n%nYour Discord profile will show where you are in Spyro Reignited Trilogy: the level, gems, dragons, lives… live. The game is only read: nothing in it is changed.
fr.FinishedLabel=[name] est installé.%n%nLancez Spyro Reignited Trilogy (app Xbox ou Steam) avec Discord ouvert : votre profil montre la carte en moins d'une minute. Pour vérifier que tout marche : « Doctor » dans le menu Démarrer.
en.FinishedLabel=[name] is installed.%n%nStart Spyro Reignited Trilogy (Xbox app or Steam) with Discord open: your profile shows the card within a minute. To check that everything works: "Doctor" in the Start menu.

[CustomMessages]
fr.StartupTask=Démarrer avec Windows (conseillé : il attend le jeu sans presque rien consommer)
en.StartupTask=Start with Windows (recommended: it waits for the game, using next to nothing)
fr.ShortcutRun=Lancer en arrière-plan
en.ShortcutRun=Start in the background
fr.ShortcutConsole=Lancer avec la console (voir ce qui est envoyé)
en.ShortcutConsole=Start with the console (see what is sent)
fr.ShortcutDoctor=Doctor (vérifier que tout marche)
en.ShortcutDoctor=Doctor (check that everything works)
fr.ShortcutSettings=Réglages (config.json)
en.ShortcutSettings=Settings (config.json)
fr.ShortcutReadme=Mode d'emploi
en.ShortcutReadme=Instructions
fr.DeleteSettings=Supprimer aussi vos réglages (config.json) et le journal ?%n%nGardez-les si vous pensez réinstaller le programme.
en.DeleteSettings=Also delete your settings (config.json) and the log?%n%nKeep them if you might install the program again.

[Tasks]
Name: "startup"; Description: "{cm:StartupTask}"

[InstallDelete]
; Compiled files of an older version
Type: filesandordirs; Name: "{app}\spyro_rpc\__pycache__"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

#ifndef TestBuild
[Icons]
Name: "{autoprograms}\{#AppName}\{cm:ShortcutRun}"; Filename: "{app}\python\pythonw.exe"; Parameters: "-m spyro_rpc"; WorkingDir: "{app}"; IconFilename: "{app}\python\pythonw.exe"
Name: "{autoprograms}\{#AppName}\{cm:ShortcutConsole}"; Filename: "{app}\SpyroRPC.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\{#AppName}\{cm:ShortcutDoctor}"; Filename: "{app}\Doctor.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\{#AppName}\{cm:ShortcutSettings}"; Filename: "{sys}\notepad.exe"; Parameters: """{app}\config.json"""
Name: "{autoprograms}\{#AppName}\{cm:ShortcutReadme}"; Filename: "{#Repository}#readme"
#endif

[Run]
; python.exe (not pythonw) hidden: the PowerShell it starts for the Startup shortcut stays hidden too
Filename: "{app}\python\python.exe"; Parameters: "-m spyro_rpc startup on"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; Tasks: startup
Filename: "{app}\python\python.exe"; Parameters: "-m spyro_rpc startup off"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; Tasks: not startup
Filename: "{app}\python\pythonw.exe"; Parameters: "-m spyro_rpc"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; The running copy stops first (the card disappears), then the start with Windows is removed
Filename: "{app}\python\python.exe"; Parameters: "-m spyro_rpc stop"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "StopProgram"
Filename: "{app}\python\python.exe"; Parameters: "-m spyro_rpc startup off"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "StartupOff"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\spyro_rpc\__pycache__"

[Code]
// Before an update: the running copy stops, so its files can be replaced. Setup starts it again at the end.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  if FileExists(ExpandConstant('{app}\python\python.exe')) then
    Exec(ExpandConstant('{app}\python\python.exe'), '-m spyro_rpc stop', ExpandConstant('{app}'), SW_HIDE,
         ewWaitUntilTerminated, ResultCode);
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Logs: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Logs := ExpandConstant('{localappdata}\SpyroRPC');
    if (FileExists(ExpandConstant('{app}\config.json')) or DirExists(Logs)) and
       (SuppressibleMsgBox(CustomMessage('DeleteSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES) then
    begin
      DeleteFile(ExpandConstant('{app}\config.json'));
      DelTree(Logs, True, True, True);
      RemoveDir(ExpandConstant('{app}'));
    end;
  end;
end;
