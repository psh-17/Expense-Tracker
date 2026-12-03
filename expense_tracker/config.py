"""
Application configuration, directory paths, and constants.
"""

import os
import sys
from pathlib import Path

# Application metadata
APP_NAME = "Personal & Family Expense Tracker"
APP_VERSION = "1.0.0"
APP_ID = "com.expensetracker.desktop"
ORG_NAME = "ExpenseTracker"

# Default financial settings
DEFAULT_INITIAL_BALANCE = 10580.0
DEFAULT_CASH_INITIAL_BALANCE = 0.0
DEFAULT_CURRENCY = "₹"
DEFAULT_CURRENCY_CODE = "INR"

# Account vs Cash transaction sources
SOURCE_ACCOUNT = "Account"
SOURCE_CASH = "Cash"
PAYMENT_SOURCES = [SOURCE_ACCOUNT, SOURCE_CASH]
DEFAULT_PAYMENT_SOURCE = SOURCE_ACCOUNT

# Categories & Types
TRANSACTION_TYPES = ["Credit", "Debit"]
PAYMENT_TYPES = ["Personal", "Family", "Grandparent's Family"]
TRANSACTION_CATEGORIES = [
    "Food",
    "Groceries",
    "Banking",
    "Entertainment",
    "Shopping",
    "Utilities",
    "Transport",
    "Healthcare",
    "Housing & Rent",
    "Education",
    "Subscriptions",
    "Salary & Income",
    "Transfers",
    "Other",
]

# Type constants
TYPE_CREDIT = "Credit"
TYPE_DEBIT = "Debit"
PAYMENT_TYPE_PERSONAL = "Personal"
PAYMENT_TYPE_FAMILY = "Family"
PAYMENT_TYPE_GRANDPARENTS = "Grandparent's Family"
DEFAULT_PAYMENT_TYPE = PAYMENT_TYPE_PERSONAL
DEFAULT_CATEGORY = "Other"


def get_app_data_dir() -> Path:
    """
    Get the persistent user data directory.
    On Windows: %APPDATA%/PersonalExpenseTracker
    Guarantees persistence across PyInstaller executable restarts and updates.
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            app_dir = Path(base) / ORG_NAME / "PersonalExpenseTracker"
        else:
            app_dir = Path.home() / "AppData" / "Roaming" / ORG_NAME / "PersonalExpenseTracker"
    else:
        app_dir = Path.home() / ".local" / "share" / "PersonalExpenseTracker"

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def get_default_database_path() -> Path:
    """
    Return path to SQLite database.
    Checks environment variable EXPENSE_TRACKER_DB_PATH for custom/test path.
    Tries user AppData directory, and gracefully falls back to local workspace data folder.
    """
    env_path = os.environ.get("EXPENSE_TRACKER_DB_PATH")
    if env_path:
        p = Path(env_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    # Try AppData first
    try:
        app_data = get_app_data_dir()
        db_file = app_data / "expense_tracker.db"
        # Test writeability
        test_file = app_data / ".write_test"
        test_file.touch(exist_ok=True)
        test_file.unlink(missing_ok=True)
        return db_file
    except (PermissionError, OSError):
        # Fallback to local workspace data folder
        local_dir = Path(__file__).resolve().parent.parent / "data"
        local_dir.mkdir(parents=True, exist_ok=True)
        return local_dir / "expense_tracker.db"


def get_assets_dir() -> Path:
    """
    Get path to assets directory (icons, styles, etc.).
    Handles both running in development and inside PyInstaller frozen bundle.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        # Running inside PyInstaller one-file/one-dir bundle
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parent.parent / "assets"


def get_app_icon_paths():
    """
    Return (ico_path, png_path) resolving bundled PyInstaller paths as well as
    workspace development paths. Either element may be None if missing on disk.
    """
    assets_dir = get_assets_dir()
    project_root = Path(__file__).resolve().parent.parent

    ico_candidates = [
        assets_dir / "expense_tracker.ico",
        project_root / "expense_tracker.ico",
    ]
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            ico_candidates.insert(0, Path(sys._MEIPASS) / "expense_tracker.ico")
        ico_candidates.append(Path(sys.executable).resolve().parent / "expense_tracker.ico")

    png_candidates = [
        assets_dir / "icon.png",
        project_root / "assets" / "icon.png",
    ]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        png_candidates.insert(0, Path(sys._MEIPASS) / "assets" / "icon.png")

    ico_path = next((p for p in ico_candidates if p.exists()), None)
    png_path = next((p for p in png_candidates if p.exists()), None)
    return ico_path, png_path

