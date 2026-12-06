@echo off
setlocal
rem Inicia el asistente sin ventana de consola.
cd /d "%~dp0"

rem Si el entorno se creo con un Python incompatible (3.14 o mas nuevo), se rehace.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2] <= (3, 13) else 1)" >nul 2>nul
    if errorlevel 1 (
        echo Hay que reinstalar con Python 3.13. Ejecuto instalar.bat...
        echo.
        call instalar.bat
    )
)

if not exist ".venv\Scripts\pythonw.exe" (
    echo Todavia no esta instalado. Ejecuto instalar.bat primero...
    echo.
    call instalar.bat
)

if not exist ".venv\Scripts\pythonw.exe" (
    echo.
    echo La instalacion no se completo, no puedo iniciar el asistente.
    pause
    exit /b 1
)

start "" ".venv\Scripts\pythonw.exe" main.py
