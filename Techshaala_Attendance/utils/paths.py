import os
import sys
from pathlib import Path


def get_bundle_dir() -> Path:
    """Return the directory containing bundled read-only resources (models, assets)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_app_dir() -> Path:
    """Return the writable application root directory (outside PyInstaller temp dir)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BUNDLE_DIR = get_bundle_dir()
APP_DIR = get_app_dir()

MODELS_DIR = BUNDLE_DIR / "models"
ASSETS_DIR = BUNDLE_DIR / "assets"

DATA_DIR = APP_DIR / "data"
DB_DIR = DATA_DIR / "database"
DB_PATH = DB_DIR / "techshaala.db"
ATTENDANCE_DIR = DATA_DIR / "attendance"
REPORTS_DIR = DATA_DIR / "reports"
BACKUPS_DIR = DATA_DIR / "backups"
PHOTOS_DIR = DATA_DIR / "photos"
CONFIG_DIR = APP_DIR / "config"
LOGS_DIR = APP_DIR / "logs"

STUDENTS_EXCEL = DATA_DIR / "students.xlsx"
MASTER_EXCEL = DATA_DIR / "attendance_master.xlsx"


def ensure_directories() -> None:
    """Create all required writable directories if they do not exist."""
    for d in (
        DATA_DIR,
        DB_DIR,
        ATTENDANCE_DIR,
        REPORTS_DIR,
        BACKUPS_DIR,
        PHOTOS_DIR,
        CONFIG_DIR,
        LOGS_DIR,
    ):
        os.makedirs(d, exist_ok=True)
