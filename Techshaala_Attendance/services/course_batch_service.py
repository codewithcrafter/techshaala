from database.db import DatabaseManager
from utils.timezone import format_datetime_iso, now_ist


class CourseBatchService:
    """Manages custom courses, custom batches, and student batch transfers."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    # --- Courses ---
    def list_courses(self, active_only: bool = False, search: str = "") -> list[dict]:
        query = """
            SELECT c.*,
                   (SELECT COUNT(*) FROM batches b WHERE b.course_id = c.id) AS batch_count,
                   (SELECT COUNT(*) FROM students s WHERE s.course_id = c.id AND s.status = 'Active') AS student_count
            FROM courses c
            WHERE 1=1
        """
        params: list = []
        if active_only:
            query += " AND c.status = 'Active'"
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (c.course_name LIKE ? OR c.course_code LIKE ?)"
            params.extend([like, like])
        query += " ORDER BY c.course_name ASC"
        with self.db.get_connection() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def add_course(self, name: str, code: str, duration: str = "", description: str = "") -> tuple[bool, str]:
        name, code = name.strip(), code.strip().upper()
        if not name or not code:
            return False, "Course Name and Course Code are required."
        now_str = format_datetime_iso(now_ist())
        try:
            with self.db.get_connection() as conn:
                dup = conn.execute(
                    "SELECT id FROM courses WHERE UPPER(course_code) = ? OR LOWER(course_name) = LOWER(?)",
                    (code, name),
                ).fetchone()
                if dup:
                    return False, f"Course '{name}' or code '{code}' already exists."
                conn.execute(
                    """
                    INSERT INTO courses (course_name, course_code, course_duration, description, status, created_at)
                    VALUES (?, ?, ?, ?, 'Active', ?)
                    """,
                    (name, code, duration.strip(), description.strip(), now_str),
                )
            return True, "Course created successfully."
        except Exception as e:
            return False, f"Error adding course: {e}"

    def set_course_status(self, course_id: int, status: str) -> None:
        with self.db.get_connection() as conn:
            conn.execute("UPDATE courses SET status = ? WHERE id = ?", (status, course_id))

    # --- Batches ---
    def list_batches(self, course_id: int | None = None, active_only: bool = False, search: str = "") -> list[dict]:
        query = """
            SELECT b.*, c.course_name,
                   (SELECT COUNT(*) FROM students s WHERE s.batch_id = b.id AND s.status = 'Active') AS student_count
            FROM batches b
            JOIN courses c ON b.course_id = c.id
            WHERE 1=1
        """
        params: list = []
        if course_id is not None:
            query += " AND b.course_id = ?"
            params.append(course_id)
        if active_only:
            query += " AND b.status = 'Active'"
        if search.strip():
            like = f"%{search.strip()}%"
            query += " AND (b.batch_name LIKE ? OR b.batch_code LIKE ? OR c.course_name LIKE ?)"
            params.extend([like, like, like])
        query += " ORDER BY b.start_time ASC, b.batch_name ASC"
        with self.db.get_connection() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_batch(self, batch_id: int) -> dict | None:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT b.*, c.course_name FROM batches b JOIN courses c ON b.course_id = c.id WHERE b.id = ?",
                (batch_id,),
            ).fetchone()
            return dict(row) if row else None

    def add_batch(
        self,
        batch_name: str,
        course_id: int,
        start_time: str,
        end_time: str,
        batch_days: str,
        max_students: int = 30,
        grace_period_min: int = 10,
        batch_code: str = "",
        start_date: str = "",
        end_date: str = "",
    ) -> tuple[bool, str]:
        if not batch_name.strip():
            return False, "Batch name is required."
        if not batch_days.strip():
            return False, "Select at least one working day."
        now_str = format_datetime_iso(now_ist())
        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO batches
                    (batch_name, batch_code, course_id, start_time, end_time, start_date, end_date,
                     batch_days, max_students, grace_period_min, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', ?)
                    """,
                    (
                        batch_name.strip(),
                        batch_code.strip().upper(),
                        course_id,
                        start_time.strip(),
                        end_time.strip(),
                        start_date.strip(),
                        end_date.strip(),
                        batch_days.strip(),
                        max_students,
                        grace_period_min,
                        now_str,
                    ),
                )
            return True, "Batch created successfully."
        except Exception as e:
            return False, f"Error creating batch: {e}"

    def set_batch_status(self, batch_id: int, status: str) -> None:
        with self.db.get_connection() as conn:
            conn.execute("UPDATE batches SET status = ? WHERE id = ?", (status, batch_id))

    def transfer_student_batch(self, student_id: str, new_batch_id: int) -> tuple[bool, str]:
        batch = self.get_batch(new_batch_id)
        if not batch:
            return False, "Target batch not found."
        now_str = format_datetime_iso(now_ist())
        with self.db.get_connection() as conn:
            conn.execute(
                "UPDATE students SET batch_id = ?, course_id = ?, updated_at = ? WHERE student_id = ?",
                (new_batch_id, batch["course_id"], now_str, student_id),
            )
        return True, f"Student transferred to {batch['batch_name']}."
