from dataclasses import dataclass
from database.db import DatabaseManager
from services.security_service import SecurityService
from utils.timezone import format_datetime_iso, now_ist


@dataclass
class AdminSession:
    username: str
    full_name: str
    logged_in_at: str


class AuthService:
    """Manages administrator authentication and sessions."""

    def __init__(self, db: DatabaseManager, security: SecurityService):
        self.db = db
        self.security = security
        self.current_session: AdminSession | None = None

    def login(self, username: str, password: str) -> tuple[bool, str]:
        username = username.strip()
        if not username or not password:
            return False, "Please enter both username and password."
        with self.db.get_connection() as conn:
            row = conn.execute("SELECT * FROM admins WHERE username = ?", (username,)).fetchone()
            if not row or not self.security.verify_password(password, row["password_hash"]):
                return False, "Invalid username or password."
            now_str = format_datetime_iso(now_ist())
            conn.execute("UPDATE admins SET last_login = ? WHERE id = ?", (now_str, row["id"]))
            self.current_session = AdminSession(
                username=row["username"],
                full_name=row["full_name"],
                logged_in_at=now_str,
            )
            return True, "Login successful."

    def logout(self) -> None:
        self.current_session = None

    def is_authenticated(self) -> bool:
        return self.current_session is not None

    def change_password(self, username: str, old_password: str, new_password: str) -> tuple[bool, str]:
        if len(new_password) < 6:
            return False, "New password must be at least 6 characters."
        with self.db.get_connection() as conn:
            row = conn.execute("SELECT * FROM admins WHERE username = ?", (username,)).fetchone()
            if not row or not self.security.verify_password(old_password, row["password_hash"]):
                return False, "Current password is incorrect."
            new_hash = self.security.hash_password(new_password)
            conn.execute("UPDATE admins SET password_hash = ? WHERE id = ?", (new_hash, row["id"]))
            return True, "Password updated successfully."
