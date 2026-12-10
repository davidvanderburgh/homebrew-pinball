@echo off
rem Starts the Jetsons: checks GitHub for a newer version first, then opens the game and its dev console.
title Jetsons Pinball
cd /d "%~dp0"
set "PS1=%~dp0update.ps1"
if exist "%~dp0app\tools\install\update.ps1" set "PS1=%~dp0app\tools\install\update.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Root "%~dp0." %*
if errorlevel 1 pause
