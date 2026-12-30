from datetime import datetime
from pathlib import Path
import numpy as np
import pytest

from database.db import DatabaseManager
from services.attendance_service import AttendanceService
from services.auth_service import AuthService
from services.backup_service import BackupService
from services.course_batch_service import CourseBatchService
from services.excel_service import ExcelService
from services.face_recognition import FaceRecognitionService
from services.security_service import SecurityService
from services.settings_service import SettingsService
from services.student_service import StudentService
from utils.timezone import IST


@pytest.fixture
def env(tmp_path: Path):
    db = DatabaseManager(tmp_path / "test.db")
    sec = SecurityService(tmp_path / ".key")
    settings = SettingsService(db)
    auth = AuthService(db, sec)
    cb = CourseBatchService(db)
    students = StudentService(db, sec)
    att = AttendanceService(db, settings)
    excel = ExcelService(db, settings)
    backup = BackupService(tmp_path / "backups")
    return db, sec, settings, auth, cb, students, att, excel, backup, tmp_path


def test_fixed_admin_login_and_zero_dummy_data(env):
    _, _, _, auth, cb, students, att, *_ = env
    ok_bad, _ = auth.login("techshaala", "wrongpass")
    assert not ok_bad
    ok_good, _ = auth.login("techshaala", "techshaala")
    assert ok_good and auth.is_authenticated()

    # Zero dummy data on fresh install
    assert len(cb.list_courses()) == 0
    assert len(cb.list_batches()) == 0
    assert len(students.list_students()) == 0
    assert att.get_dashboard_stats()["total_students"] == 0


def test_course_batch_and_registration_does_not_mark_attendance(env):
    _, _, _, _, cb, students, att, *_ = env
    ok_c, _ = cb.add_course("Python Programming", "PY", "6 Months")
    assert ok_c
    course = cb.list_courses()[0]

    ok_b, _ = cb.add_batch("Morning A", course["id"], "09:00 AM", "10:00 AM", "Mon,Tue,Wed,Thu,Fri,Sat", 30, 10, batch_code="MA01")
    assert ok_b
    batch = cb.list_batches()[0]

    ok_s, _, sid = students.register_student({
        "roll_number": "TS001",
        "full_name": "Aarav Sharma",
        "course_id": course["id"],
        "batch_id": batch["id"],
        "admission_date": "29-12-2026",
        "biometric_consent": True,
    })
    assert ok_s

    vec = np.ones(128, dtype=np.float32)
    vec /= np.linalg.norm(vec)
    ok_f, _ = students.save_face_embedding(sid, vec, 25)
    assert ok_f

    # Critical regression check: face enrollment MUST NOT create any attendance record
    assert len(att.query_records()) == 0

    # Daily batch overview should show student as Pending/Not Scheduled/Absent, never Present
    overview = att.get_daily_batch_overview("2026-12-29")
    assert len(overview) == 1
    assert overview[0]["roster"][0]["status"] != "Present"


def test_face_attendance_duplicate_prevention_and_export(env):
    _, _, _, _, cb, students, att, excel, _, tmp_path = env
    cb.add_course("Tally", "TALLY")
    c = cb.list_courses()[0]
    cb.add_batch("Morning B", c["id"], "10:00 AM", "11:00 AM", "Mon,Tue,Wed,Thu,Fri,Sat", 30, 10)
    b = cb.list_batches()[0]

    _, _, sid = students.register_student({
        "roll_number": "TS002",
        "full_name": "Priya Verma",
        "course_id": c["id"],
        "batch_id": b["id"],
        "admission_date": "29-12-2026",
    })
    st = students.get_student(sid)
    check_in = datetime(2026, 12, 29, 10, 5, 0, tzinfo=IST)
    outcome, _, rec = att.mark_face_attendance(st, check_in)
    assert outcome == "marked" and rec["status"] == "Present"

    outcome2, msg2, _ = att.mark_face_attendance(st, check_in)
    assert outcome2 == "already_marked" and "Already Marked" in msg2

    reg_path = tmp_path / "monthly.xlsx"
    ok_e, _ = excel.export_monthly_register(2026, 12, reg_path)
    assert ok_e and reg_path.exists()


def test_backup_and_verify(env):
    *_, backup, _ = env
    ok, _, zpath = backup.create_backup("upgrade_test")
    assert ok and zpath and zpath.exists()
    ok_v, _ = backup.verify_backup(zpath)
    assert ok_v
