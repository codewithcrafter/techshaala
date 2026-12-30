from datetime import datetime, timedelta
from database.db import DatabaseManager
from services.settings_service import SettingsService
from utils.timezone import (
    IST,
    format_date_iso,
    format_datetime_iso,
    format_time_display,
    now_ist,
    parse_time_12h_or_24h,
)


class AttendanceService:
    """Handles attendance rules, marking, duplicate prevention, auto-absent, and analytics."""

    def __init__(self, db: DatabaseManager, settings: SettingsService):
        self.db = db
        self.settings = settings

    def _generate_attendance_id(self, att_date_iso: str) -> str:
        compact = att_date_iso.replace("-", "")
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM attendance WHERE attendance_date = ?",
                (att_date_iso,),
            ).fetchone()
            return f"ATT-{compact}-{row['cnt'] + 1:04d}"

    def is_holiday(self, att_date_iso: str) -> tuple[bool, str]:
        dt = datetime.strptime(att_date_iso, "%Y-%m-%d").date()
        weekday = dt.strftime("%a")
        weekly_holidays = [d.strip() for d in self.settings.get("weekly_holidays", "Sun").split(",") if d.strip()]
        if weekday in weekly_holidays:
            return True, f"Weekly Holiday ({weekday})"
        with self.db.get_connection() as conn:
            row = conn.execute("SELECT description FROM holidays WHERE holiday_date = ?", (att_date_iso,)).fetchone()
            if row:
                return True, row["description"]
        return False, ""

    def calculate_status(self, batch_start_str: str, batch_end_str: str, grace_min: int, check_in_dt: datetime) -> tuple[str, str]:
        """Determine Present / Late / Outside Window based on batch timing and settings."""
        start_t = parse_time_12h_or_24h(batch_start_str)
        end_t = parse_time_12h_or_24h(batch_end_str)
        start_dt = datetime.combine(check_in_dt.date(), start_t, tzinfo=IST)
        end_dt = datetime.combine(check_in_dt.date(), end_t, tzinfo=IST)

        early_win = int(self.settings.get("early_window_min", "30"))
        allow_outside = self.settings.get("allow_outside_batch_time", "0") == "1"

        if not allow_outside:
            if check_in_dt < start_dt - timedelta(minutes=early_win):
                return "Rejected", f"Too early. Batch starts at {batch_start_str}."
            if check_in_dt > end_dt:
                return "Rejected", f"Batch session ended at {batch_end_str}."

        if check_in_dt <= start_dt + timedelta(minutes=grace_min):
            return "Present", ""
        return "Late", ""

    def mark_face_attendance(self, student: dict, check_in_dt: datetime | None = None) -> tuple[str, str, dict | None]:
        """
        Mark attendance for a recognized student.
        Returns: (outcome, message, record_dict)
        outcome in {'marked', 'already_marked', 'checkout_marked', 'rejected'}
        """
        dt = check_in_dt or now_ist()
        att_date_iso = format_date_iso(dt)
        time_disp = format_time_display(dt)

        with self.db.get_connection() as conn:
            existing = conn.execute(
                "SELECT * FROM attendance WHERE student_id = ? AND batch_id = ? AND attendance_date = ?",
                (student["student_id"], student["batch_id"], att_date_iso),
            ).fetchone()

            if existing:
                checkout_enabled = self.settings.get("checkout_mode_enabled", "0") == "1"
                if checkout_enabled and not existing["check_out_time"]:
                    now_str = format_datetime_iso(dt)
                    conn.execute(
                        "UPDATE attendance SET check_out_time = ?, updated_at = ? WHERE id = ?",
                        (time_disp, now_str, existing["id"]),
                    )
                    updated = dict(conn.execute("SELECT * FROM attendance WHERE id = ?", (existing["id"],)).fetchone())
                    return "checkout_marked", f"Check-out marked at {time_disp}", updated
                return "already_marked", f"Attendance Already Marked at {existing['check_in_time']}", dict(existing)

        grace = int(student.get("grace_period_min") or self.settings.get("grace_period_min", "10"))
        status, reason = self.calculate_status(student["batch_start_time"], student["batch_end_time"], grace, dt)
        if status == "Rejected":
            return "rejected", reason, None

        att_id = self._generate_attendance_id(att_date_iso)
        now_str = format_datetime_iso(dt)
        with self.db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO attendance (
                    attendance_id, student_id, roll_number, student_name, course_name,
                    batch_id, batch_name, batch_start_time, batch_end_time,
                    attendance_date, check_in_time, check_out_time, status, method,
                    remarks, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, 'Face Recognition', '', ?, ?)
                """,
                (
                    att_id,
                    student["student_id"],
                    student["roll_number"],
                    student["full_name"],
                    student["course_name"],
                    student["batch_id"],
                    student["batch_name"],
                    student["batch_start_time"],
                    student["batch_end_time"],
                    att_date_iso,
                    time_disp,
                    status,
                    now_str,
                    now_str,
                ),
            )
            rec = dict(conn.execute("SELECT * FROM attendance WHERE attendance_id = ?", (att_id,)).fetchone())
        return "marked", f"Attendance Marked Successfully ({status})", rec

    def mark_manual_attendance(
        self,
        student: dict,
        att_date_iso: str,
        new_status: str,
        admin_username: str,
        reason: str,
        check_in_time: str = "",
    ) -> tuple[bool, str, dict | None]:
        if not reason.strip():
            return False, "A reason is required for manual attendance.", None
        dt = now_ist()
        now_str = format_datetime_iso(dt)
        time_disp = check_in_time.strip() or (format_time_display(dt) if new_status in ("Present", "Late") else "")

        with self.db.get_connection() as conn:
            existing = conn.execute(
                "SELECT * FROM attendance WHERE student_id = ? AND batch_id = ? AND attendance_date = ?",
                (student["student_id"], student["batch_id"], att_date_iso),
            ).fetchone()

            orig_status = existing["status"] if existing else "None"
            orig_ts = existing["check_in_time"] if existing else ""

            if existing:
                conn.execute(
                    """
                    UPDATE attendance
                    SET status = ?, check_in_time = ?, method = 'Manual', remarks = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_status, time_disp, reason.strip(), now_str, existing["id"]),
                )
                att_id = existing["attendance_id"]
            else:
                att_id = self._generate_attendance_id(att_date_iso)
                conn.execute(
                    """
                    INSERT INTO attendance (
                        attendance_id, student_id, roll_number, student_name, course_name,
                        batch_id, batch_name, batch_start_time, batch_end_time,
                        attendance_date, check_in_time, check_out_time, status, method,
                        remarks, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, 'Manual', ?, ?, ?)
                    """,
                    (
                        att_id,
                        student["student_id"],
                        student["roll_number"],
                        student["full_name"],
                        student["course_name"],
                        student["batch_id"],
                        student["batch_name"],
                        student["batch_start_time"],
                        student["batch_end_time"],
                        att_date_iso,
                        time_disp,
                        new_status,
                        reason.strip(),
                        now_str,
                        now_str,
                    ),
                )

            conn.execute(
                """
                INSERT INTO manual_attendance_audit (
                    student_id, attendance_date, original_status, updated_status,
                    original_timestamp, updated_timestamp, admin_username, modified_at, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student["student_id"],
                    att_date_iso,
                    orig_status,
                    new_status,
                    orig_ts,
                    time_disp or now_str,
                    admin_username,
                    now_str,
                    reason.strip(),
                ),
            )
            rec = dict(conn.execute("SELECT * FROM attendance WHERE attendance_id = ?", (att_id,)).fetchone())
        return True, "Manual attendance saved and audited.", rec

    def auto_mark_absent_for_ended_batches(self, current_dt: datetime | None = None) -> int:
        """Mark Absent for active students whose batch has ended today without an attendance record."""
        dt = current_dt or now_ist()
        att_date_iso = format_date_iso(dt)
        is_hol, _ = self.is_holiday(att_date_iso)
        if is_hol:
            return 0

        weekday = dt.strftime("%a")
        marked_count = 0
        now_str = format_datetime_iso(dt)

        with self.db.get_connection() as conn:
            batches = conn.execute("SELECT * FROM batches WHERE status = 'Active'").fetchall()
            for b in batches:
                days = [d.strip() for d in b["batch_days"].split(",")]
                if weekday not in days:
                    continue
                end_t = parse_time_12h_or_24h(b["end_time"])
                end_dt = datetime.combine(dt.date(), end_t, tzinfo=IST)
                if dt <= end_dt:
                    continue

                students = conn.execute(
                    """
                    SELECT s.*, c.course_name
                    FROM students s
                    JOIN courses c ON s.course_id = c.id
                    WHERE s.batch_id = ? AND s.status = 'Active'
                    """,
                    (b["id"],),
                ).fetchall()

                for s in students:
                    exists = conn.execute(
                        "SELECT id FROM attendance WHERE student_id = ? AND batch_id = ? AND attendance_date = ?",
                        (s["student_id"], b["id"], att_date_iso),
                    ).fetchone()
                    if not exists:
                        att_id = self._generate_attendance_id(att_date_iso)
                        conn.execute(
                            """
                            INSERT INTO attendance (
                                attendance_id, student_id, roll_number, student_name, course_name,
                                batch_id, batch_name, batch_start_time, batch_end_time,
                                attendance_date, check_in_time, check_out_time, status, method,
                                remarks, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', 'Absent', 'Auto-System', 'Batch ended without check-in', ?, ?)
                            """,
                            (
                                att_id,
                                s["student_id"],
                                s["roll_number"],
                                s["full_name"],
                                s["course_name"],
                                b["id"],
                                b["batch_name"],
                                b["start_time"],
                                b["end_time"],
                                att_date_iso,
                                now_str,
                                now_str,
                            ),
                        )
                        marked_count += 1
        return marked_count

    def query_records(self, filters: dict | None = None) -> list[dict]:
        f = filters or {}
        query = "SELECT * FROM attendance WHERE 1=1"
        params: list = []

        if f.get("student_name"):
            query += " AND student_name LIKE ?"
            params.append(f"%{f['student_name'].strip()}%")
        if f.get("roll_number"):
            query += " AND roll_number LIKE ?"
            params.append(f"%{f['roll_number'].strip()}%")
        if f.get("student_id"):
            query += " AND student_id LIKE ?"
            params.append(f"%{f['student_id'].strip()}%")
        if f.get("course_name") and f["course_name"] != "All":
            query += " AND course_name = ?"
            params.append(f["course_name"])
        if f.get("batch_name") and f["batch_name"] != "All":
            query += " AND batch_name = ?"
            params.append(f["batch_name"])
        if f.get("status") and f["status"] != "All":
            query += " AND status = ?"
            params.append(f["status"])
        if f.get("method") and f["method"] != "All":
            query += " AND method = ?"
            params.append(f["method"])
        if f.get("date_from"):
            query += " AND attendance_date >= ?"
            params.append(f["date_from"])
        if f.get("date_to"):
            query += " AND attendance_date <= ?"
            params.append(f["date_to"])

        query += " ORDER BY attendance_date DESC, id DESC"
        with self.db.get_connection() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_dashboard_stats(self) -> dict:
        today_iso = format_date_iso(now_ist().date())
        with self.db.get_connection() as conn:
            total_students = conn.execute("SELECT COUNT(*) AS c FROM students").fetchone()["c"]
            active_students = conn.execute("SELECT COUNT(*) AS c FROM students WHERE status = 'Active'").fetchone()["c"]
            total_courses = conn.execute("SELECT COUNT(*) AS c FROM courses WHERE status = 'Active'").fetchone()["c"]
            active_batches = conn.execute("SELECT COUNT(*) AS c FROM batches WHERE status = 'Active'").fetchone()["c"]
            present_today = conn.execute(
                "SELECT COUNT(*) AS c FROM attendance WHERE attendance_date = ? AND status = 'Present'",
                (today_iso,),
            ).fetchone()["c"]
            late_today = conn.execute(
                "SELECT COUNT(*) AS c FROM attendance WHERE attendance_date = ? AND status = 'Late'",
                (today_iso,),
            ).fetchone()["c"]
            absent_today = conn.execute(
                "SELECT COUNT(*) AS c FROM attendance WHERE attendance_date = ? AND status = 'Absent'",
                (today_iso,),
            ).fetchone()["c"]

        attended = present_today + late_today
        pct = round((attended / active_students) * 100, 1) if active_students > 0 else 0.0
        return {
            "total_students": total_students,
            "active_students": active_students,
            "present_today": present_today,
            "late_today": late_today,
            "absent_today": absent_today,
            "total_courses": total_courses,
            "active_batches": active_batches,
            "attendance_pct": pct,
        }

    def get_daily_batch_overview(self, target_date_iso: str | None = None) -> list[dict]:
        """Return chronological batch overview with complete scheduled student rosters for target_date_iso."""
        now = now_ist()
        date_iso = target_date_iso or format_date_iso(now.date())
        target_date = datetime.strptime(date_iso, "%Y-%m-%d").date()
        weekday = target_date.strftime("%a")
        is_hol, hol_desc = self.is_holiday(date_iso)

        with self.db.get_connection() as conn:
            batches = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT b.*, c.course_name
                    FROM batches b
                    JOIN courses c ON b.course_id = c.id
                    WHERE b.status = 'Active'
                    ORDER BY b.start_time ASC, b.batch_name ASC
                    """
                ).fetchall()
            ]
            att_rows = conn.execute(
                "SELECT * FROM attendance WHERE attendance_date = ?", (date_iso,)
            ).fetchall()
            att_map = {(r["student_id"], r["batch_id"]): dict(r) for r in att_rows}

            overview: list[dict] = []
            for b in batches:
                days = [d.strip() for d in b["batch_days"].split(",")]
                scheduled_today = (weekday in days) and not is_hol
                start_t = parse_time_12h_or_24h(b["start_time"])
                end_t = parse_time_12h_or_24h(b["end_time"])
                start_dt = datetime.combine(target_date, start_t, tzinfo=IST)
                end_dt = datetime.combine(target_date, end_t, tzinfo=IST)

                if is_hol:
                    session_status = f"Holiday ({hol_desc})"
                elif not scheduled_today:
                    session_status = "Not Scheduled"
                elif now < start_dt:
                    session_status = "Upcoming"
                elif start_dt <= now <= end_dt:
                    session_status = "In Progress"
                else:
                    session_status = "Completed"

                students = [
                    dict(s)
                    for s in conn.execute(
                        """
                        SELECT s.*, c.course_name
                        FROM students s
                        JOIN courses c ON s.course_id = c.id
                        WHERE s.batch_id = ? AND s.status = 'Active'
                        ORDER BY s.roll_number ASC
                        """,
                        (b["id"],),
                    ).fetchall()
                ]

                counts = {"Present": 0, "Late": 0, "Absent": 0, "Pending": 0, "Leave": 0}
                roster: list[dict] = []
                for s in students:
                    rec = att_map.get((s["student_id"], b["id"]))
                    if rec:
                        st = rec["status"]
                        check_in = rec["check_in_time"]
                        method = rec["method"]
                    elif is_hol:
                        st, check_in, method = "Holiday", "", "-"
                    elif not scheduled_today:
                        st, check_in, method = "Not Scheduled", "", "-"
                    elif now > end_dt:
                        st, check_in, method = "Absent", "", "Pending Cutoff"
                    else:
                        st, check_in, method = "Pending", "", "-"

                    if st in counts:
                        counts[st] += 1

                    roster.append({
                        "student_id": s["student_id"],
                        "roll_number": s["roll_number"],
                        "full_name": s["full_name"],
                        "course_name": s["course_name"],
                        "batch_name": b["batch_name"],
                        "timing": f"{b['start_time']} - {b['end_time']}",
                        "attendance_date": date_iso,
                        "check_in_time": check_in,
                        "status": st,
                        "method": method,
                    })

                total = len(students)
                attended = counts["Present"] + counts["Late"]
                pct = round((attended / total) * 100, 1) if total > 0 else 0.0

                overview.append({
                    "batch": b,
                    "session_status": session_status,
                    "total_students": total,
                    "counts": counts,
                    "attendance_pct": pct,
                    "roster": roster,
                })
        return overview
