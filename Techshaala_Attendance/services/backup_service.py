import hashlib
import json
import os
import shutil
import zipfile
from datetime import timedelta
from pathlib import Path
from utils.paths import BACKUPS_DIR, CONFIG_DIR, DB_PATH
from utils.timezone import now_ist


class BackupService:
    """Handles encrypted/integrity-verified backups and restoration."""

    def __init__(self, backup_dir: Path | None = None):
        self.backup_dir = backup_dir or BACKUPS_DIR
        os.makedirs(self.backup_dir, exist_ok=True)

    @staticmethod
    def _sha256(file_path: Path) -> str:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def create_backup(self, prefix: str = "manual") -> tuple[bool, str, Path | None]:
        ts = now_ist().strftime("%Y%m%d_%H%M%S")
        zip_path = self.backup_dir / f"techshaala_backup_{prefix}_{ts}.zip"
        try:
            manifest = {"created_at": ts, "files": {}}
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                if DB_PATH.exists():
                    zf.write(DB_PATH, arcname="database/techshaala.db")
                    manifest["files"]["database/techshaala.db"] = self._sha256(DB_PATH)
                key_file = CONFIG_DIR / ".techshaala.key"
                if key_file.exists():
                    zf.write(key_file, arcname="config/.techshaala.key")
                    manifest["files"]["config/.techshaala.key"] = self._sha256(key_file)
                zf.writestr("manifest.json", json.dumps(manifest, indent=2))
            return True, f"Backup created: {zip_path.name}", zip_path
        except Exception as e:
            return False, f"Backup failed: {e}", None

    def verify_backup(self, zip_path: Path) -> tuple[bool, str]:
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                if "manifest.json" not in zf.namelist():
                    return False, "Missing manifest.json in backup."
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                for arcname, expected_hash in manifest.get("files", {}).items():
                    data = zf.read(arcname)
                    actual_hash = hashlib.sha256(data).hexdigest()
                    if actual_hash != expected_hash:
                        return False, f"Integrity check failed for {arcname}."
            return True, "Backup integrity verified."
        except Exception as e:
            return False, f"Verification error: {e}"

    def restore_backup(self, zip_path: Path) -> tuple[bool, str]:
        ok, msg = self.verify_backup(zip_path)
        if not ok:
            return False, msg
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                if "database/techshaala.db" in zf.namelist():
                    os.makedirs(DB_PATH.parent, exist_ok=True)
                    with open(DB_PATH, "wb") as f:
                        f.write(zf.read("database/techshaala.db"))
                if "config/.techshaala.key" in zf.namelist():
                    os.makedirs(CONFIG_DIR, exist_ok=True)
                    with open(CONFIG_DIR / ".techshaala.key", "wb") as f:
                        f.write(zf.read("config/.techshaala.key"))
            return True, "Backup restored successfully. Please restart the application."
        except Exception as e:
            return False, f"Restore failed: {e}"

    def list_backups(self) -> list[Path]:
        return sorted(self.backup_dir.glob("techshaala_backup_*.zip"), reverse=True)

    def cleanup_old_backups(self, retention_days: int = 30) -> int:
        cutoff = now_ist() - timedelta(days=retention_days)
        removed = 0
        for p in self.list_backups():
            mtime = p.stat().st_mtime
            if mtime < cutoff.timestamp():
                p.unlink(missing_ok=True)
                removed += 1
        return removed
