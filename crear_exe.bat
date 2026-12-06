@echo off
rem Genera dist\AsistenteVirtual\AsistenteVirtual.exe con PyInstaller.
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install pyinstaller
set "EXTRA="
for %%M in (vosk edge_tts kokoro_onnx espeakng_loader phonemizer piper pyopenjtalk) do (
    ".venv\Scripts\python.exe" -c "import %%M" >nul 2>nul && call set "EXTRA=%%EXTRA%% --collect-all %%M"
)
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --windowed --name AsistenteVirtual ^
    --icon assets\skins\default\icono.png ^
    --add-data "assets;assets" %EXTRA% main.py
echo.
echo El ejecutable quedo en dist\AsistenteVirtual\
pause
