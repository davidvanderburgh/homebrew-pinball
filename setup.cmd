@echo off
rem Get this folder ready to run the game on a Windows PC. Run it once, and again after a big update.
rem It installs Python 3.13 and Godot with winget if they are missing, then the game's own parts.
setlocal
cd /d %~dp0

where git >nul 2>nul
if errorlevel 1 (
  echo Installing Git...
  winget install --id Git.Git -e --accept-source-agreements --accept-package-agreements
  echo Git is installed. Close this window, open a new one and run setup.cmd again.
  goto :end
)

py -3.13 -c "print()" >nul 2>nul
if errorlevel 1 (
  echo Installing Python 3.13...
  winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements
  if errorlevel 1 goto :failed
)

set "FOUND="
where godot >nul 2>nul && set "FOUND=1"
if defined GODOT set "FOUND=1"
if exist "%LOCALAPPDATA%\Microsoft\WinGet\Packages\GodotEngine.GodotEngine*" set "FOUND=1"
if not defined FOUND (
  echo Installing Godot...
  winget install --id GodotEngine.GodotEngine -e --accept-source-agreements --accept-package-agreements
  if errorlevel 1 goto :failed
)

if not exist .venv\Scripts\python.exe (
  echo Making the game's own Python folder...
  py -3.13 -m venv .venv
  if errorlevel 1 goto :failed
)
echo Installing the pinball framework...
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :failed
echo Fetching the display add-on...
.venv\Scripts\python tools\setup_gmc.py
if errorlevel 1 goto :failed

echo.
echo Ready. Double-click dev.cmd to play the Jetsons on this PC.
goto :end

:failed
echo.
echo Setup stopped: the step above did not finish. Fix what it says and run setup.cmd again.

:end
endlocal
pause
