import io
import json
import shutil
from pathlib import Path
import numpy as np
import openpyxl
from database.db import DatabaseManager
from services.security_service import SecurityService
from utils.paths import PHOTOS_DIR
from utils.timezone import format_datetime_iso, now_ist


class StudentService:
    """Manages student profiles, biometric templates, and bulk import."""

    def __init__(self, db: DatabaseManager, security: SecurityService):
        self.db = db
        self.security = security

    def generate_student_id(self) -> str:
        year = now_ist().year
        prefix = f"TS-{year}-"
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT student_id FROM students WHERE student_id LIKE ? ORDER BY id DESC LIMIT 1",
                (f"{prefix}%",),
            ).fetchone()
            if row:
                try:
                    last_num = int(row["student_id"].split("-")[-1])
                    return f"{prefix}{last_num + 1:04d}"
                except ValueError:
                    pass
            count_row = conn.execute("SELECT COUNT(*) AS cnt FROM students").fetchone()
            return f"{prefix}{count_row['cnt'] + 1:04d}"

    def roll_number_exists(self, roll_number: str, exclude_student_id: str | None = None) -> bool:
        with self.db.get_connection() as conn:
            if exclude_student_id:
                row = conn.execute(
                    "SELECT id FROM students WHERE LOWER(roll_number) = LOWER(?) AND student_id != ?",
                    (roll_number.strip(), exclude_student_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT id FROM students WHERE LOWER(roll_number) = LOWER(?)",
                    (roll_number.strip(),),
                ).fetchone()
            return row is not None

    def register_student(self, data: dict) -> tuple[bool, str, str]:
        roll = data.get("roll_number", "").strip()
        name = data.get("full_name", "").strip()
        if not roll or not name:
            return False, "Roll Number and Full Name are required.", ""
        if self.roll_number_exists(roll):
            return False, f"Roll Number '{roll}' already exists.", ""

        student_id = data.get("student_id") or self.generate_student_id()
        now_str = format_datetime_iso(now_ist())
        photo_dest = ""
        src_photo = data.get("photo_path", "")
        if src_photo and Path(src_photo).exists():
            ext = Path(src_photo).suffix or ".jpg"
            dest = PHOTOS_DIR / f"{student_id}{ext}"
            shutil.copy2(src_photo, dest)
            photo_dest = str(dest)

        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO students (
                        student_id, roll_number, full_name, father_name, mobile, email,
                        course_id, batch_id, admission_date, completion_date, photo_path,
                        status, biometric_consent, guardian_consent, face_registered,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        student_id,
                        roll,
                        name,
                        data.get("father_name", "").strip(),
                        data.get("mobile", "").strip(),
                        data.get("email", "").strip(),
                        int(data["course_id"]),
                        int(data["batch_id"]),
                        data.get("admission_date", ""),
                        data.get("completion_date", ""),
                        photo_dest,
                        data.get("status", "Active"),
                        int(bool(data.get("biometric_consent", False))),
                        int(bool(data.get("guardian_consent", False))),
                        now_str,
                        now_str,
                    ),
                )
            return True, "Student registered successfully.", student_id
        except Exception as e:
            return False, f"Database error: {e}", ""

    def update_student(self, student_id: str, data: dict) -> tuple[bool, str]:
        roll = data.get("roll_number", "").strip()
        name = data.get("full_name", "").strip()
        if not roll or not name:
            return False, "Roll Number and Full Name are required."
        if self.roll_number_exists(roll, exclude_student_id=student_id):
            return False, f"Roll Number '{roll}' is already assigned to another student."

        now_str = format_datetime_iso(now_ist())
        photo_clause = ""
        params: list = [
            roll,
            name,
            data.get("father_name", "").strip(),
            data.get("mobile", "").strip(),
            data.get("email", "").strip(),
            int(data["course_id"]),
            int(data["batch_id"]),
            data.get("admission_date", ""),
            data.get("completion_date", ""),
            data.get("status", "Active"),
            now_str,
        ]
        src_photo = data.get("photo_path", "")
        if src_photo and Path(src_photo).exists():
            ext = Path(src_photo).suffix or ".jpg"
            dest = PHOTOS_DIR / f"{student_id}{ext}"
            if Path(src_photo).resolve() != dest.resolve():
                shutil.copy2(src_photo, dest)
            photo_clause = ", photo_path = ?"
            params.append(str(dest))

        params.append(student_id)
        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    f"""
                    UPDATE students
                    SET roll_number = ?, full_name = ?, father_name = ?, mobile = ?, email = ?,
                        course_id = ?, batch_id = ?, admission_date = ?, completion_date = ?,
                        status = ?, updated_at = ? {photo_clause}
                    WHERE student_id = ?
                    """,
                    params,
                )
            return True, "Student updated successfully."
        except Exception as e:
            return False, f"Error updating student: {e}"

    def set_student_status(self, student_id: str, status: str) -> None:
        now_str = format_datetime_iso(now_ist())
        with self.db.get_connection() as conn:
            conn.execute(
                "UPDATE students SET status = ?, updated_at = ? WHERE student_id = ?",
                (status, now_str, student_id),
            )

    def save_face_embedding(self, student_id: str, embedding: np.ndarray, sample_count: int) -> tuple[bool, str]:
        """Encrypt and store the averaged/normalized SFace embedding for a student."""
        buf = io.BytesIO()
        np.save(buf, embedding.astype(np.float32))
        encrypted = self.security.encrypt_bytes(buf.getvalue())
        now_str = format_datetime_iso(now_ist())
        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO face_embeddings (student_id, encrypted_embedding, sample_count, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(student_id) DO UPDATE SET
                        encrypted_embedding = excluded.encrypted_embedding,
                        sample_count = excluded.sample_count,
                        updated_at = excluded.updated_at
                    """,
                    (student_id, encrypted, sample_count, now_str, now_str),
                )
                conn.execute(
                    "UPDATE students SET face_registered = 1, updated_at = ? WHERE student_id = ?",
                    (now_str, student_id),
                )
            return True, "Face template saved securely."
        except Exception as e:
            return False, f"Failed to save face template: {e}"

    def delete_biometric_data(self, student_id: str) -> tuple[bool, str]:
        """Consent withdrawal: delete biometric template while preserving historical attendance."""
        now_str = format_datetime_iso(now_ist())
        with self.db.get_connection() as conn:
            conn.execute("DELETE FROM face_embeddings WHERE student_id = ?", (student_id,))
            conn.execute(
                "UPDATE students SET face_registered = 0, biometric_consent = 0, updated_at = ? WHERE student_id = ?",
                (now_str, student_id),
            )
        return True, "Biometric data deleted. Historical attendance preserved."

    def load_all_embeddings(self) -> list[tuple[str, np.ndarray]]:
        """Load and decrypt all active students' face embeddings."""
        results: list[tuple[str, np.ndarray]] = []
        with self.db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT fe.student_id, fe.encrypted_embedding
                FROM face_embeddings fe
                JOIN students s ON fe.student_id = s.student_id
                WHERE s.status = 'Active' AND s.face_registered = 1
                """
            ).fetchall()
        for r in rows:
            try:
                raw = self.security.decrypt_bytes(r["encrypted_embedding"])
                emb = np.load(io.BytesIO(raw))
                results.append((r["student_id"], emb))
            except Exception:
                continue
        return results

    def get_student(self, student_id: str) -> dict | None:
        with self.db.get_connection() as conn:
            row = conn.execute(
                """
                SELECT s.*, c.course_name, b.batch_name, b.start_time AS batch_start_time,
                       b.end_time AS batch_end_time, b.grace_period_min, b.batch_days
                FROM students s
                JOIN courses c ON s.course_id = c.id
                JOIN batches b ON s.batch_id = b.id
                WHERE s.student_id = ?
                """,
                (student_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_students(self, search: str = "", status: str = "All", course_id: int | None = None, batch_id: int | None = None) -> list[dict]:
        query = """
            SELECT s.*, c.course_name, b.batch_name, b.start_time AS batch_start_time, b.end_time AS batch_end_time
            FROM students s
            JOIN courses c ON s.course_id = c.id
            JOIN batches b ON s.batch_id = b.id
            WHERE 1=1
        """
        params: list = []
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (s.full_name LIKE ? OR s.roll_number LIKE ? OR s.student_id LIKE ?)"
            params.extend([like, like, like])
        if status != "All":
            query += " AND s.status = ?"
            params.append(status)
        if course_id is not None:
            query += " AND s.course_id = ?"
            params.append(course_id)
        if batch_id is not None:
            query += " AND s.batch_id = ?"
            params.append(batch_id)
        query += " ORDER BY s.id DESC"
        with self.db.get_connection() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    @staticmethod
    def generate_import_template(dest_path: Path) -> None:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Students_Import_Template"
        headers = [
            "Roll Number", "Full Name", "Father Name", "Mobile", "Email",
            "Course Name", "Batch Name", "Admission Date (DD-MM-YYYY)", "Completion Date (DD-MM-YYYY)", "Status"
        ]
        ws.append(headers)
        ws.append(["TS101", "Aarav Sharma", "Rajesh Sharma", "9876543210", "aarav@example.com", "Python Programming", "Morning C", "29-12-2026", "29-06-2027", "Active"])
        wb.save(dest_path)

    def import_from_excel(self, file_path: Path) -> tuple[int, int, list[str]]:
        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        imported, skipped = 0, 0
        errors: list[str] = []

        with self.db.get_connection() as conn:
            courses = {r["course_name"].lower(): r["id"] for r in conn.execute("SELECT id, course_name FROM courses").fetchall()}
            batches = {r["batch_name"].lower(): r["id"] for r in conn.execute("SELECT id, batch_name FROM batches").fetchall()}

        for idx, row in enumerate(rows, start=2):
            if not row or not row[0] or not row[1]:
                continue
            roll = str(row[0]).strip()
            name = str(row[1]).strip()
            c_name = str(row[5] or "").strip().lower()
            b_name = str(row[6] or "").strip().lower()
            if c_name not in courses or b_name not in batches:
                skipped += 1
                errors.append(f"Row {idx}: Unknown course '{row[5]}' or batch '{row[6]}'")
                continue
            ok, msg, _ = self.register_student({
                "roll_number": roll,
                "full_name": name,
                "father_name": str(row[2] or ""),
                "mobile": str(row[3] or ""),
                "email": str(row[4] or ""),
                "course_id": courses[c_name],
                "batch_id": batches[b_name],
                "admission_date": str(row[7] or ""),
                "completion_date": str(row[8] or ""),
                "status": str(row[9] or "Active"),
            })
            if ok:
                imported += 1
            else:
                skipped += 1
                errors.append(f"Row {idx}: {msg}")
        return imported, skipped, errors
