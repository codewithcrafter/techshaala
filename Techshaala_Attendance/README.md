# Techshaala Face Recognition Attendance Management System

A 100% offline, Windows-based desktop Face Recognition Attendance Management System built for **Techshaala Computer Institute**.

## Features
- **100% Offline**: Uses OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) and SFace (`face_recognition_sface_2021dec.onnx`) bundled locally. No internet, cloud, or dlib required.
- **Admin Security**: First-time setup, PBKDF2-HMAC-SHA256 password hashing, encrypted biometric templates (Fernet AES), and separate Kiosk Mode.
- **Live Face Attendance Kiosk**: Multi-frame stability, quality checks, basic liveness verification, 3-second confirmation reset, duplicate attendance prevention, and optional offline voice announcement.
- **Excel Synchronization**: Automatic daily (`data/attendance/YYYY/Month/DD-MM-YYYY.xlsx`), master (`data/attendance_master.xlsx`), and student (`data/students.xlsx`) Excel sync with file-lock queuing and retry.
- **Reports & Backups**: Monthly Attendance Register (`P/A/L/LV/H/NS`), filtered XLSX/CSV exports, and SHA-256 verified ZIP backups.

## Installation & Launch
1. Double-click `install.bat` (requires Python 3.12 on first setup).
2. Double-click `run.bat` to launch the application.

## Building Standalone Windows EXE
1. Run `build_exe.bat`.
2. Distribute the `dist\Techshaala_Attendance\` folder. Run `Techshaala_Attendance.exe`. Writable `data/`, `config/`, and `logs/` folders are created next to the executable.
