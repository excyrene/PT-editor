@echo off
setlocal
cd /d "%~dp0"

set "PYW=.venv\Scripts\pythonw.exe"

if not exist "%PYW%" goto :noenv
start "" "%PYW%" -m pteditor
exit /b 0

:noenv
echo.
echo   Python environment not found in this folder.
echo   Please run these commands first:
echo.
echo     python -m venv .venv
echo     .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
echo     .venv\Scripts\python.exe -m pip install -e .
echo.
pause
exit /b 1
