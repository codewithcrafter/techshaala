# Techshaala Attendance System — Major Upgrade Progress

## Audit & Root Cause Findings
- **Dummy Data Seeding**: `database/db.py` previously seeded `DEFAULT_COURSES` and `DEFAULT_BATCHES` on every initialization.
- **First-Time Setup**: `services/auth_service.py` and `modules/login.py` previously required first-time admin account creation instead of fixed `techshaala` / `techshaala` credentials.
- **Camera / HighDPI**: `face_attendance.py` and `student_registration.py` used `ImageTk.PhotoImage` instead of `ctk.CTkImage`, causing HighDPI warnings.
- **Registration vs Attendance**: Enforced strict architectural separation so `StudentRegistrationFrame` and `StudentService` never import or call `AttendanceService`.

## Upgrade Checklist
- [x] Pre-upgrade database backup check
- [ ] Fixed `techshaala` / `techshaala` authentication & DB migration
- [ ] Remove all predefined dummy courses/batches
- [ ] Custom Course & Batch Management (cards, weekday checkboxes, time picker, transfer)
- [ ] 4-Step Student Registration Wizard (strictly separated from attendance)
- [ ] Daily Batch Attendance Dashboard (chronological batch cards, expandable student list)
- [ ] Complete UI Redesign (`#0F172A`, `#2563EB`, `#F8FAFC`, categorized sidebar)
- [ ] Multi-sheet Daily Excel Export & Regression Tests
