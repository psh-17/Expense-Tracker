"""
Build automation script for PyInstaller packaging.
Creates a standalone, windowed Windows executable with embedded icon and assets.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from expense_tracker.utils.uninstaller import uninstall_previous_modules

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
BUILD_DIR = BASE_DIR / "build"
ASSETS_DIR = BASE_DIR / "assets"
ICO_PATH = BASE_DIR / "expense_tracker.ico"
MAIN_SCRIPT = BASE_DIR / "main.py"


def clean_previous_builds():
    """Uninstall previous packaged builds, caches, and stale app modules."""
    print("🧹 Uninstalling previous build artifacts and cached modules...")
    report = uninstall_previous_modules(BASE_DIR, stop_processes=True, clean_temp=True)
    if report.stopped_processes:
        print(f"   Stopped running app: {', '.join(report.stopped_processes)}")
    if report.uninstalled_packages:
        print(f"   Uninstalled stale packages: {', '.join(report.uninstalled_packages)}")
    print(f"   Removed {len(report.removed_paths)} previous build/cache item(s).")


def build():
    clean_previous_builds()

    # Ensure icon files exist in both project root and assets directory
    if not ICO_PATH.exists() or not (ASSETS_DIR / "icon.png").exists():
        from expense_tracker.utils.icon_generator import generate_app_icon
        generate_app_icon(ICO_PATH, ASSETS_DIR / "icon.png")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ICO_PATH, ASSETS_DIR / "expense_tracker.ico")

    print(f"📦 Packaging Windows Executable with PyInstaller...")

    # Build command
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",  # No console window
        "--name=PersonalExpenseTracker",
        f"--icon={ICO_PATH}",
        f"--add-data={ASSETS_DIR};assets",
        f"--add-data={ICO_PATH};.",
        "--hidden-import=PySide6.QtCore",
        "--hidden-import=PySide6.QtGui",
        "--hidden-import=PySide6.QtWidgets",
        "--hidden-import=matplotlib.backends.backend_qtagg",
        "--hidden-import=openpyxl",
        "--hidden-import=reportlab",
        "--hidden-import=sqlite3",
        "--hidden-import=import_icici_statement",
        "--collect-all=reportlab",
        "--collect-all=matplotlib",
        "--onefile",  # Self-contained single-file executable for easy sharing to other laptops
        str(MAIN_SCRIPT),
    ]

    print("Executing:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(BASE_DIR))
    if res.returncode != 0:
        print("❌ PyInstaller build failed!")
        sys.exit(res.returncode)

    exe_path = DIST_DIR / "PersonalExpenseTracker.exe"
    if not exe_path.exists():
        exe_path = DIST_DIR / "PersonalExpenseTracker" / "PersonalExpenseTracker.exe"

    if exe_path.exists():
        if sys.platform == "win32":
            try:
                import ctypes
                # Notify Windows Explorer/Taskbar to refresh cached executable icons
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
            except Exception:
                pass
        print(f"\n✅ Standalone Windows Application built successfully!")
        print(f"📁 Output Location: {exe_path}")
        print(f"📊 Size: {exe_path.stat().st_size / (1024 * 1024):.2f} MB")
        print("\n💡 You can copy this single .exe file to any Windows computer without installing Python!")


if __name__ == "__main__":
    build()

