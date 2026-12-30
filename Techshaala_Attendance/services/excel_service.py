import calendar
import csv
import json
import os
from datetime import datetime
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from database.db import DatabaseManager
from services.settings_service import SettingsService
from utils.paths import ATTENDANCE_DIR, MASTER_EXCEL, STUDENTS_EXCEL
from utils.timezone import format_date_display, format_datetime_iso, now_ist

ATTENDANCE_HEADERS = [
    "Serial Number",
    "Attendance ID",
    "Student ID",
    "Roll Number",
    "Student Name",
    "Course",
    "Batch",
    "Batch Start Time",
    "Batch End Time",
    "Attendance Date",
    "Check-In Time",
    "Check-Out Time",
    "Attendance Status",
    "Attendance Method",
    "Remarks",
]

STATUS_FILLS = {
    "Present": PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid"),
    "Late": PatternFill(start_color="FFE5B4", end_color="FFE5B4", fill_type="solid"),
    "Absent": PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid"),
    "Leave": PatternFill(start_color="D1ECF1", end_color="D1ECF1", fill_type="solid"),
}


class ExcelService:
    """Handles formatted Excel synchronization, file-lock queuing, and report exports."""

    def __init__(self, db: DatabaseManager, settings: SettingsService):
        self.db = db
        self.settings = settings

    def _style_attendance_sheet(self, ws, title: str, records: list[dict]) -> None:
        inst_name = self.settings.get("institute_name", "Techshaala Computer Institute")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(ATTENDANCE_HEADERS))
        ws["A1"] = inst_name
        ws["A1"].font = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
        ws["A1"].fill = PatternFill(start_color="0F2C59", end_color="0F2C59", fill_type="solid")
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(ATTENDANCE_HEADERS))
        ws["A2"] = title
        ws["A2"].font = Font(name="Calibri", size=12, bold=True, color="0F2C59")
        ws["A2"].fill = PatternFill(start_color="E8F4F8", end_color="E8F4F8", fill_type="solid")
        ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 22

        header_row = 4
        header_fill = PatternFill(start_color="008080", end_color="008080", fill_type="solid")
        for col_idx, h in enumerate(ATTENDANCE_HEADERS, start=1):
            cell = ws.cell(row=header_row, column=col_idx, value=h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")

        alt_fill = PatternFill(start_color="F7F9FC", end_color="F7F9FC", fill_type="solid")
        present_cnt = late_cnt = absent_cnt = leave_cnt = 0

        for idx, rec in enumerate(records, start=1):
            r_num = header_row + idx
            st = rec.get("status", "")
            if st == "Present":
                present_cnt += 1
            elif st == "Late":
                late_cnt += 1
            elif st == "Absent":
                absent_cnt += 1
            elif st == "Leave":
                leave_cnt += 1

            row_vals = [
                idx,
                rec.get("attendance_id", ""),
                rec.get("student_id", ""),
                rec.get("roll_number", ""),
                rec.get("student_name", ""),
                rec.get("course_name", ""),
                rec.get("batch_name", ""),
                rec.get("batch_start_time", ""),
                rec.get("batch_end_time", ""),
                format_date_display(rec.get("attendance_date", "")),
                rec.get("check_in_time", ""),
                rec.get("check_out_time", ""),
                st,
                rec.get("method", ""),
                rec.get("remarks", ""),
            ]
            for c_idx, val in enumerate(row_vals, start=1):
                cell = ws.cell(row=r_num, column=c_idx, value=val)
                if c_idx == 13 and st in STATUS_FILLS:
                    cell.fill = STATUS_FILLS[st]
                    cell.font = Font(bold=True)
                elif idx % 2 == 0:
                    cell.fill = alt_fill

        summary_row = header_row + len(records) + 2
        ws.cell(row=summary_row, column=1, value="Summary:").font = Font(bold=True)
        ws.cell(
            row=summary_row,
            column=2,
            value=f"Total: {len(records)} | Present: {present_cnt} | Late: {late_cnt} | Absent: {absent_cnt} | Leave: {leave_cnt}",
        ).font = Font(bold=True)

        ws.freeze_panes = f"A{header_row + 1}"
        ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(ATTENDANCE_HEADERS))}{header_row + max(len(records), 1)}"

        for col_idx in range(1, len(ATTENDANCE_HEADERS) + 1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                [len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(header_row, header_row + len(records) + 1)]
                or [12]
            )
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 36)

    def _safe_save_workbook(self, wb: openpyxl.Workbook, path: Path) -> tuple[bool, str]:
        os.makedirs(path.parent, exist_ok=True)
        try:
            wb.save(path)
            return True, ""
        except PermissionError as e:
            return False, f"File locked/open in Excel: {e}"
        except Exception as e:
            return False, str(e)

    def sync_students_excel(self) -> tuple[bool, str]:
        """Synchronize all non-biometric student records to data/students.xlsx."""
        with self.db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT s.student_id, s.roll_number, s.full_name, s.father_name, s.mobile, s.email,
                       c.course_name, b.batch_name, b.start_time, b.end_time,
                       s.admission_date, s.completion_date, s.status, s.face_registered
                FROM students s
                JOIN courses c ON s.course_id = c.id
                JOIN batches b ON s.batch_id = b.id
                ORDER BY s.id ASC
                """
            ).fetchall()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Students"
        headers = [
            "Student ID", "Roll Number", "Full Name", "Father Name", "Mobile", "Email",
            "Course", "Batch", "Batch Start", "Batch End", "Admission Date", "Completion Date",
            "Status", "Face Registered",
        ]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="0F2C59", end_color="0F2C59", fill_type="solid")
        for r in rows:
            ws.append([
                r["student_id"], r["roll_number"], r["full_name"], r["father_name"],
                r["mobile"], r["email"], r["course_name"], r["batch_name"],
                r["start_time"], r["end_time"], r["admission_date"], r["completion_date"],
                r["status"], "Yes" if r["face_registered"] else "No",
            ])
        ws.freeze_panes = "A2"
        return self._safe_save_workbook(wb, STUDENTS_EXCEL)

    def sync_attendance_record(self, att_date_iso: str) -> tuple[bool, str]:
        """Sync daily Excel file and master Excel file for the given date."""
        dt = datetime.strptime(att_date_iso, "%Y-%m-%d")
        year_str = dt.strftime("%Y")
        month_name = dt.strftime("%B")
        date_disp = dt.strftime("%d-%m-%Y")
        daily_path = ATTENDANCE_DIR / year_str / month_name / f"{date_disp}.xlsx"

        with self.db.get_connection() as conn:
            daily_records = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM attendance WHERE attendance_date = ? ORDER BY id ASC",
                    (att_date_iso,),
                ).fetchall()
            ]
            all_records = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM attendance ORDER BY attendance_date DESC, id DESC"
                ).fetchall()
            ]

        wb_daily = openpyxl.Workbook()
        ws_daily = wb_daily.active
        ws_daily.title = date_disp
        self._style_attendance_sheet(ws_daily, f"Daily Attendance Report - {date_disp}", daily_records)
        ok1, err1 = self._safe_save_workbook(wb_daily, daily_path)
        if not ok1:
            self._queue_sync("DAILY", str(daily_path), {"date": att_date_iso}, err1)

        wb_master = openpyxl.Workbook()
        ws_master = wb_master.active
        ws_master.title = "Master Attendance"
        self._style_attendance_sheet(ws_master, "Master Attendance Register", all_records)
        ok2, err2 = self._safe_save_workbook(wb_master, MASTER_EXCEL)
        if not ok2:
            self._queue_sync("MASTER", str(MASTER_EXCEL), {"date": att_date_iso}, err2)

        if ok1 and ok2:
            return True, "Synced to Excel"
        return False, f"Queued for retry ({err1 or err2})"

    def _queue_sync(self, att_id: str, target_path: str, payload: dict, err: str) -> None:
        now_str = format_datetime_iso(now_ist())
        with self.db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO excel_sync_queue (attendance_id, target_path, payload_json, status, attempts, last_error, created_at)
                VALUES (?, ?, ?, 'pending', 1, ?, ?)
                """,
                (att_id, target_path, json.dumps(payload), err, now_str),
            )

    def process_pending_queue(self) -> int:
        """Retry any queued Excel syncs that failed due to file locks."""
        with self.db.get_connection() as conn:
            pending = conn.execute("SELECT * FROM excel_sync_queue WHERE status = 'pending'").fetchall()
        resolved = 0
        for item in pending:
            payload = json.loads(item["payload_json"])
            ok, err = self.sync_attendance_record(payload["date"])
            with self.db.get_connection() as conn:
                if ok:
                    conn.execute("UPDATE excel_sync_queue SET status = 'done' WHERE id = ?", (item["id"],))
                    resolved += 1
                else:
                    conn.execute(
                        "UPDATE excel_sync_queue SET attempts = attempts + 1, last_error = ? WHERE id = ?",
                        (err, item["id"]),
                    )
        return resolved

    def get_pending_queue_count(self) -> int:
        with self.db.get_connection() as conn:
            return conn.execute("SELECT COUNT(*) AS c FROM excel_sync_queue WHERE status = 'pending'").fetchone()["c"]

    def export_records(self, records: list[dict], dest_path: Path, title: str, fmt: str = "xlsx") -> tuple[bool, str]:
        if fmt.lower() == "csv":
            try:
                os.makedirs(dest_path.parent, exist_ok=True)
                with open(dest_path, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow(ATTENDANCE_HEADERS)
                    for idx, rec in enumerate(records, start=1):
                        writer.writerow([
                            idx, rec.get("attendance_id", ""), rec.get("student_id", ""),
                            rec.get("roll_number", ""), rec.get("student_name", ""),
                            rec.get("course_name", ""), rec.get("batch_name", ""),
                            rec.get("batch_start_time", ""), rec.get("batch_end_time", ""),
                            format_date_display(rec.get("attendance_date", "")),
                            rec.get("check_in_time", ""), rec.get("check_out_time", ""),
                            rec.get("status", ""), rec.get("method", ""), rec.get("remarks", ""),
                        ])
                return True, f"Exported to {dest_path}"
            except Exception as e:
                return False, str(e)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Report"
        self._style_attendance_sheet(ws, title, records)
        return self._safe_save_workbook(wb, dest_path)

    def export_monthly_register(self, year: int, month: int, dest_path: Path) -> tuple[bool, str]:
        """Generate Monthly Attendance Register (Dates 1..31, P/A/L/LV/H/NS, summary & %)."""
        days_in_month = calendar.monthrange(year, month)[1]
        month_prefix = f"{year:04d}-{month:02d}-"
        leave_counts = self.settings.get("leave_counts_as_attended", "0") == "1"
        weekly_holidays = [d.strip() for d in self.settings.get("weekly_holidays", "Sun").split(",") if d.strip()]

        with self.db.get_connection() as conn:
            students = conn.execute(
                """
                SELECT s.student_id, s.roll_number, s.full_name, c.course_name, b.batch_name, b.batch_days
                FROM students s
                JOIN courses c ON s.course_id = c.id
                JOIN batches b ON s.batch_id = b.id
                WHERE s.status = 'Active'
                ORDER BY s.roll_number ASC
                """
            ).fetchall()
            att_rows = conn.execute(
                "SELECT student_id, attendance_date, status FROM attendance WHERE attendance_date LIKE ?",
                (f"{month_prefix}%",),
            ).fetchall()
            hol_rows = conn.execute(
                "SELECT holiday_date FROM holidays WHERE holiday_date LIKE ?",
                (f"{month_prefix}%",),
            ).fetchall()

        hol_set = {r["holiday_date"] for r in hol_rows}
        att_map = {(r["student_id"], r["attendance_date"]): r["status"] for r in att_rows}
        code_map = {"Present": "P", "Absent": "A", "Late": "L", "Leave": "LV"}

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"{calendar.month_abbr[month]}_{year}"

        headers = ["Roll Number", "Student Name", "Course", "Batch"] + [str(d) for d in range(1, 32)] + [
            "Total Present", "Total Absent", "Total Late", "Total Leave", "Total Working Days", "Attendance %"
        ]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="0F2C59", end_color="0F2C59", fill_type="solid")

        for s in students:
            batch_days = [d.strip() for d in s["batch_days"].split(",")]
            row_vals = [s["roll_number"], s["full_name"], s["course_name"], s["batch_name"]]
            p_cnt = a_cnt = l_cnt = lv_cnt = work_days = 0

            for d in range(1, 32):
                if d > days_in_month:
                    row_vals.append("")
                    continue
                date_iso = f"{year:04d}-{month:02d}-{d:02d}"
                wday = datetime(year, month, d).strftime("%a")
                if date_iso in hol_set or wday in weekly_holidays:
                    row_vals.append("H")
                    continue
                if wday not in batch_days:
                    row_vals.append("NS")
                    continue

                work_days += 1
                st = att_map.get((s["student_id"], date_iso), "")
                code = code_map.get(st, "-")
                row_vals.append(code)
                if code == "P":
                    p_cnt += 1
                elif code == "A":
                    a_cnt += 1
                elif code == "L":
                    l_cnt += 1
                elif code == "LV":
                    lv_cnt += 1

            attended = p_cnt + l_cnt + (lv_cnt if leave_counts else 0)
            pct = round((attended / work_days) * 100, 1) if work_days > 0 else 0.0
            row_vals.extend([p_cnt, a_cnt, l_cnt, lv_cnt, work_days, f"{pct}%"])
            ws.append(row_vals)

        ws.freeze_panes = "E2"
        return self._safe_save_workbook(wb, dest_path)
