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

echo Lancement Instagram Closer Bot cible Arthurnlm.
echo Dossier: %INSTAGRAM_CLOSER_ROOT%
echo.

node .\instagram_inbox_bot.mjs --target Arthurnlm --watch --runs 999999 --interval-ms 5000 --send --max-replies 1 --max-scrolls 0 --show-threads --debug-inbox

echo.
echo Instagram Closer Bot Arthurnlm ferme. Appuie sur une touche pour quitter.
pause >nul
