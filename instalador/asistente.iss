; Instalador por usuario (no pide permisos de administrador). Lo compila construir.ps1.
#ifndef Version
  #define Version "0.0.0"
#endif
#ifndef Origen
  #define Origen "..\build\app"
#endif

[Setup]
AppId={{6F1B7A52-3C0E-4B7D-9D56-A51F0C1E7B21}
AppName=Asistente Virtual
AppVersion={#Version}
AppPublisher=Asistente Virtual
DefaultDirName={localappdata}\Programs\AsistenteVirtual
DefaultGroupName=Asistente Virtual
PrivilegesRequired=lowest
OutputBaseFilename=Setup-AsistenteVirtual-{#Version}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=Asistente Virtual
#ifdef Icono
SetupIconFile={#Icono}
UninstallDisplayIcon={app}\icono.ico
#endif
InfoBeforeFile={#Origen}\CREDITOS.txt

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked

[Files]
Source: "{#Origen}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
#ifdef Icono
Source: "{#Icono}"; DestDir: "{app}"; Flags: ignoreversion
#endif

[Icons]
; pythonw = sin ventana de consola
Name: "{group}\Asistente Virtual"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\icono.ico"
Name: "{userdesktop}\Asistente Virtual"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\icono.ico"; Tasks: escritorio

[Registry]
; si el usuario activó "abrir con Windows", se limpia al desinstalar
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "AsistenteVirtual"; ValueType: none; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; Description: "Abrir el asistente ahora"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; lo que se instala después desde Ajustes (motores de voz) vive adentro de python\ y se borra también
Type: filesandordirs; Name: "{app}"
; tus datos (recordatorios, notas, config, voces) quedan en %APPDATA%\AsistenteVirtual y NO se borran
