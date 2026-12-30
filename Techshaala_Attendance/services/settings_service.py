from datetime import datetime
from database.db import DatabaseManager
from utils.timezone import format_datetime_iso, now_ist


class SettingsService:
    """Manages persistent application settings, holidays, and clock integrity."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get(self, key: str, default: str = "") -> str:
        with self.db.get_connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def get_all(self) -> dict[str, str]:
        with self.db.get_connection() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def set(self, key: str, value: str) -> None:
        with self.db.get_connection() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )

    def set_many(self, updates: dict[str, str]) -> None:
        with self.db.get_connection() as conn:
            for k, v in updates.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (k, str(v)),
                )

    def check_clock_jump(self) -> tuple[bool, str]:
        """Detect unusual backward system-clock changes (> 5 minutes)."""
        last_str = self.get("last_seen_timestamp", "")
        current = now_ist()
        if last_str:
            try:
                last_dt = datetime.fromisoformat(last_str)
                diff_sec = (current - last_dt).total_seconds()
                if diff_sec < -300:
                    return True, (
                        f"System clock appears to have moved backward! "
                        f"Last recorded: {last_str}, Current: {format_datetime_iso(current)}"
                    )
            except Exception:
                pass
        self.set("last_seen_timestamp", format_datetime_iso(current))
        return False, ""

    def list_holidays(self) -> list[dict]:
        with self.db.get_connection() as conn:
            rows = conn.execute("SELECT * FROM holidays ORDER BY holiday_date ASC").fetchall()
            return [dict(r) for r in rows]

    def add_holiday(self, holiday_date_iso: str, description: str) -> tuple[bool, str]:
        if not holiday_date_iso or not description.strip():
            return False, "Date and description are required."
        try:
            with self.db.get_connection() as conn:
                conn.execute(
                    "INSERT INTO holidays (holiday_date, description) VALUES (?, ?)",
                    (holiday_date_iso, description.strip()),
                )
            return True, "Holiday added."
        except Exception as e:
            return False, f"Could not add holiday: {e}"

    def delete_holiday(self, holiday_id: int) -> None:
        with self.db.get_connection() as conn:
            conn.execute("DELETE FROM holidays WHERE id = ?", (holiday_id,))
