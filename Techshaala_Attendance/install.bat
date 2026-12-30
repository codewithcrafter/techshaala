@echo off
echo ===================================================
echo  Techshaala Attendance System - Dependency Installer
echo ===================================================
py -3.12 -m venv .venv
if %errorlevel% neq 0 (
    echo Python 3.12 not found. Please install Python 3.12.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Installation complete! Run run.bat to launch the application.
pause
