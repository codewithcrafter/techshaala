# Techshaala Face Recognition Attendance Management System - Implementation Progress

## Status Overview
- [x] Project directory structure initialized
- [ ] Database schema & migrations
- [ ] Security & authentication service
- [ ] Core services (courses, batches, students, attendance rules)
- [ ] Computer vision services (YuNet face detection, SFace recognition, liveness)
- [ ] Excel synchronization & reporting service
- [ ] Backup & restore service
- [ ] GUI modules (Login, Dashboard, Kiosk, Registration, Management, Records, Manual, Reports, Settings)
- [ ] Automated test suite
- [ ] Windows EXE packaging (PyInstaller)
- [ ] Documentation (README.md, installation & user guide)

## Notes
- Target Python: 3.12 (`py -3.12`)
- Face Detection/Recognition: OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) + SFace (`face_recognition_sface_2021dec.onnx`)
- Database: SQLite (`data/database/techshaala.db`)
- Timezone: `Asia/Kolkata`
