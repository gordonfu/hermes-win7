@echo off
REM DLL load diagnostic. Run ON the Windows 7 PC (double-click or cmd).
REM Writes DLL-FIX-REPORT.txt beside this file.
set "ROOT=%~dp0"
if not exist "%ROOT%runtime\python\python.exe" (
  echo Portable Python not found under "%ROOT%runtime\python" & pause & exit /b 1
)
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
"%ROOT%runtime\python\python.exe" "%ROOT%dll-diag.py"
echo.
pause