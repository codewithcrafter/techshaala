import base64
import hashlib
import hmac
import os
from pathlib import Path
from cryptography.fernet import Fernet
from utils.paths import CONFIG_DIR


class SecurityService:
    """Handles password hashing, verification, and local AES/Fernet encryption."""

    def __init__(self, key_path: Path | None = None):
        self.key_path = key_path or (CONFIG_DIR / ".techshaala.key")
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        os.makedirs(self.key_path.parent, exist_ok=True)
        if self.key_path.exists():
            return self.key_path.read_bytes().strip()
        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        return key

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
        salt = os.urandom(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return f"{base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        """Verify password against stored PBKDF2-HMAC-SHA256 hash."""
        try:
            salt_b64, dk_b64 = stored_hash.split("$", 1)
            salt = base64.b64decode(salt_b64)
            expected_dk = base64.b64decode(dk_b64)
            actual_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
            return hmac.compare_digest(actual_dk, expected_dk)
        except Exception:
            return False

    def encrypt_bytes(self, data: bytes) -> bytes:
        """Encrypt raw bytes using local Fernet key."""
        return self._fernet.encrypt(data)

    def decrypt_bytes(self, token: bytes) -> bytes:
        """Decrypt Fernet token back to raw bytes."""
        return self._fernet.decrypt(token)
