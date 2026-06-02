@echo off
setlocal
chcp 65001 >nul

set "INSTAGRAM_CLOSER_ROOT=C:\Users\pierr\Documents\Codex\2026-05-25\cr-e-une-ia-de-r"

if not exist "%INSTAGRAM_CLOSER_ROOT%\package.json" (
  echo Instagram Closer Bot introuvable:
  echo %INSTAGRAM_CLOSER_ROOT%
  echo.
  pause
  exit /b 1
)

cd /d "%INSTAGRAM_CLOSER_ROOT%"

echo Tests Instagram Closer Bot.
echo Dossier: %INSTAGRAM_CLOSER_ROOT%
echo.

npm.cmd run check
if errorlevel 1 goto end

node .\test_arthurnlm_training.mjs
node .\test_scope_resolver.mjs
node .\test_conversation_brain.mjs

:end
echo.
echo Tests termines. Appuie sur une touche pour quitter.
pause >nul
