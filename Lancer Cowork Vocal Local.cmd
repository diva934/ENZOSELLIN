@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "WHISPER_MODEL=base"
set "WHISPER_LANGUAGE=fr"
set "VOICE_SECONDS=5"

echo Cowork Vocal Local
echo Parle apres le message d'enregistrement. Ctrl+C pour quitter le mode boucle.
echo.

".venv\Scripts\python.exe" voice_command.py --loop

echo.
echo Cowork Vocal Local ferme. Appuie sur une touche pour quitter.
pause >nul
