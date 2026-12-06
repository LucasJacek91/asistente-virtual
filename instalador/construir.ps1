<#
 Arma Setup-AsistenteVirtual.exe: un instalador que NO necesita que el usuario tenga Python.
 Hay que correrlo en Windows, con internet y con Inno Setup 6 instalado (https://jrsoftware.org/isinfo.php).

   powershell -ExecutionPolicy Bypass -File instalador\construir.ps1
   (opcional) -PythonVersion 3.13.7

 Que hace:
   1. Baja Python "embeddable" de python.org (zip chico, sin instalador) y lo deja en build\app\python
   2. Le habilita pip e instala requirements.txt adentro (solo PySide6, psutil, pillow)
   3. Copia el programa y compila el instalador con Inno Setup
 NO incluye motores ni voces (Kokoro, Piper, Vosk, edge-tts): el usuario los baja con un boton desde Ajustes.
#>
param([string]$PythonVersion = "3.13.7")

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$build = Join-Path $raiz "build"
$destino = Join-Path $build "app"
$py = Join-Path $destino "python"

$version = (Select-String -Path (Join-Path $raiz "app\__init__.py") -Pattern '__version__\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "== Asistente Virtual v$version, Python $PythonVersion =="

if (Test-Path $build) { Remove-Item $build -Recurse -Force }
New-Item -ItemType Directory -Path $py | Out-Null

# 1) Python embebido
$zip = Join-Path $build "python-embed.zip"
$url = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip"
Write-Host "Bajando $url"
Invoke-WebRequest $url -OutFile $zip
Expand-Archive $zip -DestinationPath $py

# 2) habilitar site-packages y que "import app" encuentre la carpeta de arriba (..)
$pth = Get-ChildItem $py -Filter "python3*._pth" | Select-Object -First 1
$stem = $pth.BaseName.Replace("._pth", "")
Set-Content -Path $pth.FullName -Encoding ASCII -Value @("$stem.zip", ".", "..", "Lib\site-packages", "import site")

# 3) pip + dependencias
$pip = Join-Path $build "get-pip.py"
Invoke-WebRequest "https://bootstrap.pypa.io/get-pip.py" -OutFile $pip
& (Join-Path $py "python.exe") $pip --no-warn-script-location
if ($LASTEXITCODE) { throw "fallo get-pip" }
& (Join-Path $py "python.exe") -m pip install --no-warn-script-location -r (Join-Path $raiz "requirements.txt")
if ($LASTEXITCODE) { throw "fallo pip install" }

# 4) el programa
Copy-Item (Join-Path $raiz "main.py") $destino
Copy-Item (Join-Path $raiz "requirements.txt") $destino
Copy-Item (Join-Path $raiz "app") (Join-Path $destino "app") -Recurse
Copy-Item (Join-Path $raiz "assets") (Join-Path $destino "assets") -Recurse
Copy-Item (Join-Path $raiz "CREDITOS.txt") $destino
Get-ChildItem $destino -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 5) icono (.ico) a partir del PNG de la skin por defecto
$ico = Join-Path $build "icono.ico"
& (Join-Path $py "python.exe") -c "from PIL import Image; im=Image.open(r'$raiz\assets\skins\default\icono.png').convert('RGBA'); im.save(r'$ico', sizes=[(16,16),(32,32),(48,48),(256,256)])"

# 6) compilar
$iscc = @("$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "No encuentro Inno Setup 6. Instalalo (en PowerShell: winget install JRSoftware.InnoSetup) o desde https://jrsoftware.org/isinfo.php y volve a correr esto." }
& $iscc "/DVersion=$version" "/DOrigen=$destino" "/DIcono=$ico" "/O$raiz\dist" (Join-Path $PSScriptRoot "asistente.iss")
if ($LASTEXITCODE) { throw "fallo Inno Setup" }
Write-Host "`nListo: $raiz\dist\Setup-AsistenteVirtual-$version.exe"
