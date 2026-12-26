@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto python_fallback
py -3 -m venv .venv
if errorlevel 1 goto failed
goto install
:python_fallback
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Setup complete. Run Start_Controller_Studio.cmd.
pause
exit /b 0
:failed
echo.
echo Setup failed. Install 64-bit Python 3.10 or newer, then retry.
pause
exit /b 1
