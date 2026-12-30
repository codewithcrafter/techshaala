import sqlite3
from pathlib import Path
from services.security_service import SecurityService
from utils.paths import DB_PATH, ensure_directories

DEFAULT_SETTINGS = {
    "institute_name": "Techshaala Computer Institute",
    "institute_logo": "",
    "camera_index": "0",
    "camera_resolution": "640x480",
    "recognition_threshold": "0.42",
    "liveness_enabled": "1",
    "confirmation_delay_sec": "3",
    "sound_enabled": "1",
    "voice_enabled": "0",
    "grace_period_min": "10",
    "early_window_min": "30",
    "late_window_min": "45",
    "cutoff_after_end_min": "0",
    "allow_outside_batch_time": "0",
    "checkout_mode_enabled": "0",
    "weekly_holidays": "Sun",
    "leave_counts_as_attended": "0",
    "theme_mode": "light",
    "auto_backup_enabled": "1",
    "backup_retention_days": "30",
    "last_seen_timestamp": "",
}


class DatabaseManager:
    """SQLite database manager with schema initialization, safe migrations, and zero dummy data."""

    def __init__(self, db_path: Path | None = None):
        ensure_directories()
        self.db_path = db_path or DB_PATH
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def init_db(self) -> None:
        with self.get_connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL DEFAULT 'Administrator',
                    created_at TEXT NOT NULL,
                    last_login TEXT
                );

                CREATE TABLE IF NOT EXISTS courses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_name TEXT UNIQUE NOT NULL,
                    course_code TEXT UNIQUE NOT NULL,
                    course_duration TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Active',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_name TEXT UNIQUE NOT NULL,
                    batch_code TEXT DEFAULT '',
                    course_id INTEGER NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    start_date TEXT DEFAULT '',
                    end_date TEXT DEFAULT '',
                    batch_days TEXT NOT NULL DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
                    max_students INTEGER NOT NULL DEFAULT 30,
                    grace_period_min INTEGER NOT NULL DEFAULT 10,
                    status TEXT NOT NULL DEFAULT 'Active',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT UNIQUE NOT NULL,
                    roll_number TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    father_name TEXT DEFAULT '',
                    mobile TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    course_id INTEGER NOT NULL,
                    batch_id INTEGER NOT NULL,
                    admission_date TEXT NOT NULL,
                    completion_date TEXT DEFAULT '',
                    photo_path TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Active',
                    biometric_consent INTEGER NOT NULL DEFAULT 0,
                    guardian_consent INTEGER NOT NULL DEFAULT 0,
                    face_registered INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE RESTRICT,
                    FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS face_embeddings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT UNIQUE NOT NULL,
                    encrypted_embedding BLOB NOT NULL,
                    sample_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    attendance_id TEXT UNIQUE NOT NULL,
                    student_id TEXT NOT NULL,
                    roll_number TEXT NOT NULL,
                    student_name TEXT NOT NULL,
                    course_name TEXT NOT NULL,
                    batch_id INTEGER NOT NULL,
                    batch_name TEXT NOT NULL,
                    batch_start_time TEXT NOT NULL,
                    batch_end_time TEXT NOT NULL,
                    attendance_date TEXT NOT NULL,
                    check_in_time TEXT DEFAULT '',
                    check_out_time TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    method TEXT NOT NULL,
                    remarks TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(student_id, batch_id, attendance_date),
                    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS manual_attendance_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    attendance_date TEXT NOT NULL,
                    original_status TEXT DEFAULT '',
                    updated_status TEXT NOT NULL,
                    original_timestamp TEXT DEFAULT '',
                    updated_timestamp TEXT NOT NULL,
                    admin_username TEXT NOT NULL,
                    modified_at TEXT NOT NULL,
                    reason TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS holidays (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    holiday_date TEXT UNIQUE NOT NULL,
                    description TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS excel_sync_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    attendance_id TEXT NOT NULL,
                    target_path TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            self._run_migrations(conn)
            self._seed_system_defaults(conn)

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        """Safely add new columns to existing tables without losing data."""
        course_cols = {r["name"] for r in conn.execute("PRAGMA table_info(courses)").fetchall()}
        if "course_duration" not in course_cols:
            conn.execute("ALTER TABLE courses ADD COLUMN course_duration TEXT DEFAULT ''")

        batch_cols = {r["name"] for r in conn.execute("PRAGMA table_info(batches)").fetchall()}
        if "batch_code" not in batch_cols:
            conn.execute("ALTER TABLE batches ADD COLUMN batch_code TEXT DEFAULT ''")
        if "start_date" not in batch_cols:
            conn.execute("ALTER TABLE batches ADD COLUMN start_date TEXT DEFAULT ''")
        if "end_date" not in batch_cols:
            conn.execute("ALTER TABLE batches ADD COLUMN end_date TEXT DEFAULT ''")

    def _seed_system_defaults(self, conn: sqlite3.Connection) -> None:
        from utils.timezone import format_datetime_iso, now_ist

        now_str = format_datetime_iso(now_ist())
        pw_hash = SecurityService.hash_password("techshaala")
        conn.execute(
            """
            INSERT INTO admins (username, password_hash, full_name, created_at)
            VALUES ('techshaala', ?, 'Techshaala Administrator', ?)
            ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash
            """,
            (pw_hash, now_str),
        )

        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, v),
            )
