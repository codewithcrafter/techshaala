@echo off
cd /d "%~dp0"
echo Building Techshaala_Attendance.exe ...
call .venv\Scripts\activate.bat
pyinstaller --noconfirm --clean --onedir --windowed ^
    --name Techshaala_Attendance ^
    --add-data "models;models" ^
    --add-data "assets;assets" ^
    --hidden-import openpyxl ^
    --hidden-import pandas ^
    --hidden-import matplotlib.backends.backend_tkagg ^
    --hidden-import pyttsx3.drivers ^
    --hidden-import pyttsx3.drivers.sapi5 ^
    main.py
echo.
echo Build complete! Output is in dist\Techshaala_Attendance\Techshaala_Attendance.exe
pause
