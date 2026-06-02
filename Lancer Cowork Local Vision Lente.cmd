@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "BROWSER_USE_MODEL=qwen2.5vl:7b"
set "BROWSER_USE_OLLAMA_URL=http://127.0.0.1:11434"
set "BROWSER_USE_VISION=true"
set "BROWSER_USE_SETUP_LOGGING=true"
set "BROWSER_USE_CONFIG_DIR=%~dp0.browseruse"
set "BROWSER_USE_PROFILES_DIR=%~dp0.browseruse\profiles"
set "BROWSER_USE_DOWNLOADS_DIR=%~dp0downloads"
set "ANONYMIZED_TELEMETRY=false"
set "BROWSER_USE_ANONYMIZED_TELEMETRY=false"

".venv\Scripts\python.exe" cowork_local.py --vision

echo.
echo Cowork Local Vision lente ferme. Appuie sur une touche pour quitter.
pause >nul
