@echo off
rem Build build\installer\Jetsons-Pinball-Setup.exe. Needs Inno Setup 6 (winget install JRSoftware.InnoSetup).
setlocal
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup 6 was not found.
  exit /b 1
)
"%ISCC%" /Q "%~dp0jetsons.iss"
if errorlevel 1 exit /b 1
echo Built build\installer\Jetsons-Pinball-Setup.exe
endlocal
