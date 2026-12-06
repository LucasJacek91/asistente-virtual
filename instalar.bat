@echo off
setlocal
rem Crea un entorno virtual (.venv) e instala las dependencias. Se hace una sola vez.
cd /d "%~dp0"

if not exist "main.py" (
    echo.
    echo No encuentro main.py en esta carpeta.
    echo Descomprimi el zip completo antes: clic derecho sobre el zip, "Extraer todo".
    echo.
    pause
    exit /b 1
)

rem --- Buscar Python 3.13, 3.12, 3.11 o 3.10 (las voces sin internet no andan en 3.14+) ---
set "PY="
set "CHEQUEO=import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)"
for %%V in (3.13 3.12 3.11 3.10) do (
    if not defined PY (
        py -%%V -c "%CHEQUEO%" >nul 2>nul
        if not errorlevel 1 set "PY=py -%%V"
    )
)
for %%V in (313 312 311 310) do (
    if not defined PY (
        if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe""
    )
)
if not defined PY (
    python -c "%CHEQUEO%" >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    echo.
    echo No encontre Python 3.13 ^(ni 3.12, 3.11 o 3.10^) en esta PC.
    echo Si tenes Python 3.14 o mas nuevo, las voces sin internet no funcionan con el.
    echo Te abro la pagina de descarga: baja "Python 3.13", instalalo
    echo y despues volve a ejecutar instalar.bat
    echo.
    start "" "https://www.python.org/downloads/windows/"
    pause
    exit /b 1
)

echo Usando Python:
%PY% --version
echo.

rem --- Si el entorno viejo se creo con otro Python (por ejemplo 3.14), se borra y se rehace ---
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "%CHEQUEO%" >nul 2>nul
    if errorlevel 1 (
        echo El entorno anterior usa una version de Python incompatible. Lo rehago...
        rmdir /s /q ".venv"
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo Creando entorno virtual...
    %PY% -m venv .venv
    if errorlevel 1 goto :error
)

echo Instalando dependencias, puede tardar un par de minutos...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo Instalando el buscador web (opcional, si falla no pasa nada)...
".venv\Scripts\python.exe" -m pip install ddgs
if errorlevel 1 echo No se pudo instalar ddgs: la busqueda web va a usar otra fuente.

echo.
echo Instalando la voz del asistente (Microsoft, online; opcional)...
".venv\Scripts\python.exe" -m pip install edge-tts
if errorlevel 1 echo No se pudo instalar edge-tts: la voz se puede instalar despues desde Ajustes.

echo.
echo Instalando el reconocimiento de voz (opcional, para hablarle por microfono)...
".venv\Scripts\python.exe" -m pip install vosk sounddevice
if errorlevel 1 echo No se pudo instalar el microfono: todo lo demas anda igual.

echo.
echo ==========================================
echo  Listo. Ahora ejecuta iniciar.bat
echo ==========================================
echo.
pause
exit /b 0

:error
echo.
echo Hubo un error durante la instalacion. Copia el mensaje de arriba y pasamelo.
echo.
pause
exit /b 1
