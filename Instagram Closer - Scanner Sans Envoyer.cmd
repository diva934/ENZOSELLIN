@echo off
setlocal
chcp 65001 >nul

set "INSTAGRAM_CLOSER_ROOT=C:\Users\pierr\Documents\Codex\2026-05-25\cr-e-une-ia-de-r"

if not exist "%INSTAGRAM_CLOSER_ROOT%\instagram_inbox_bot.mjs" (
  echo Instagram Closer Bot introuvable:
  echo %INSTAGRAM_CLOSER_ROOT%
  echo.
  pause
  exit /b 1
)

cd /d "%INSTAGRAM_CLOSER_ROOT%"

echo Scan Instagram Closer Bot sans envoyer.
echo Dossier: %INSTAGRAM_CLOSER_ROOT%
echo.

node .\instagram_inbox_bot.mjs --runs 1 --interval-ms 5000 --max-replies 5 --max-scrolls 0 --show-threads --debug-inbox

echo.
echo Scan termine. Appuie sur une touche pour quitter.
pause >nul
