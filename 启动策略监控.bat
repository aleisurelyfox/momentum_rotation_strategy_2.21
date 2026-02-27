@echo off
set "SCRIPT_DIR=%~dp0"
set "PYTHONPATH=%SCRIPT_DIR%;%SCRIPT_DIR%lib"
cd /d "%SCRIPT_DIR%"

echo [DEBUG] Current DIR: %CD%
echo [DEBUG] Python version:
python --version

echo [DEBUG] Starting Data Update...
python data/data_updater.py
echo [DEBUG] Data update finished with exit code: %ERRORLEVEL%

echo [DEBUG] Starting GUI...
python utils/strategy_widget.py --skip-update
echo [DEBUG] GUI finished with exit code: %ERRORLEVEL%

echo.
echo [DEBUG] Script finished. Press any key to close.
pause
