@echo off
setlocal EnableExtensions
REM Portable launcher. Uses only this folder. Does not change User PATH.
set "ROOT=%~dp0"
set "HERMES_HOME=%ROOT%data"
set "PYTHONPATH=%ROOT%app\hermes-agent"
set "PATH=%ROOT%runtime\node;%ROOT%runtime\git\cmd;%ROOT%runtime\rg;%ROOT%runtime\python;%ROOT%runtime\python\Scripts;%PATH%"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PATH=%ROOT%runtime\git\mingw64\bin;%ROOT%runtime\git\usr\bin;%PATH%"
set "HERMES_GIT_BASH_PATH=%ROOT%runtime\git\usr\bin\bash.exe"
set "VIRTUAL_ENV="
set "HERMES_CUA_DRIVER_CMD=%ROOT%runtime\cua-driver\cua-driver.exe"
set "AGENT_BROWSER_EXECUTABLE_PATH=%ROOT%runtime\browser\Supermium\chrome.exe"
if not exist "%HERMES_HOME%" mkdir "%HERMES_HOME%"
"%ROOT%runtime\python\python.exe" "%ROOT%hermes-portable.py" %*
set "RC=%ERRORLEVEL%"
if not "%~1"=="" exit /b %RC%
if not "%RC%"=="0" (
  echo.
  echo Hermes exited with code %RC%.
  pause
)
exit /b %RC%
