@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "BROWSER_USE_MODEL=qwen2.5:7b-instruct"
set "BROWSER_USE_OLLAMA_URL=http://127.0.0.1:11434"
set "BROWSER_USE_VISION=false"
set "BROWSER_USE_SETUP_LOGGING=false"
set "BROWSER_USE_CONFIG_DIR=%~dp0.browseruse"
set "BROWSER_USE_PROFILES_DIR=%~dp0.browseruse\profiles"
set "BROWSER_USE_DOWNLOADS_DIR=%~dp0downloads"
set "ANONYMIZED_TELEMETRY=false"
set "BROWSER_USE_ANONYMIZED_TELEMETRY=false"

".venv\Scripts\python.exe" run_browser_use.py

echo.
echo Browser-use local ferme. Appuie sur une touche pour quitter.
pause >nul
