@echo off
REM Console-fix diagnostic. Run ON the Windows 7 PC (double-click or cmd).
REM Writes console-fix-report.txt beside error.log.
set "ROOT=%~dp0"
if not exist "%ROOT%runtime\python\python.exe" (
  echo Portable Python not found under "%ROOT%runtime\python" & pause & exit /b 1
)
"%ROOT%runtime\python\python.exe" "%ROOT%console-diag.py"
echo.
pause