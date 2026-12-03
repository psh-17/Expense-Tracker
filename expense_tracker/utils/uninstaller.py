"""
Uninstaller and cleanup utilities for Personal & Family Expense Tracker.

Removes previous built/packaged app modules, cached Python bytecode,
stale PyInstaller temporary folders, any pip-installed copies of the app
package, and (optionally) third-party pip dependencies or AppData files.
"""

from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Iterable, List, Optional, Sequence

from expense_tracker.config import ORG_NAME

APP_EXECUTABLE_NAMES = ("PersonalExpenseTracker.exe",)
APP_PACKAGE_NAMES = {
    "expense-tracker",
    "personal-expense-tracker",
    "personalexpensetracker",
    "expense-calculator",
}
SKIP_WALK_DIRS = {".git", ".venv", "venv", "env", ".mypy_cache", ".pytest_cache"}


@dataclass
class UninstallReport:
    """Summary of removed modules, packages, processes, and any skipped paths."""

    stopped_processes: List[str] = field(default_factory=list)
    removed_paths: List[str] = field(default_factory=list)
    uninstalled_packages: List[str] = field(default_factory=list)
    skipped_paths: List[str] = field(default_factory=list)


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def get_installed_package_names() -> dict[str, str]:
    """Return mapping of normalized package name -> original distribution name."""
    installed: dict[str, str] = {}
    for dist in metadata.distributions():
        raw_name = dist.metadata.get("Name")
        if raw_name:
            installed[_normalize_pkg_name(raw_name)] = raw_name
    return installed


def parse_requirements_file(requirements_path: Path) -> List[str]:
    """Extract package names from a requirements.txt file."""
    if not requirements_path.exists():
        return []

    packages: List[str] = []
    for raw_line in requirements_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "--")):
            continue
        # Strip environment markers and extras, then version specifiers
        line = line.split(";", 1)[0].strip()
        line = line.split("[", 1)[0].strip()
        pkg = re.split(r"[<>=!~@\s]", line, maxsplit=1)[0].strip()
        if pkg:
            packages.append(pkg)
    return packages


def stop_running_app_processes(
    process_names: Sequence[str] = APP_EXECUTABLE_NAMES,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> List[str]:
    """Terminate running instances of packaged app executables on Windows."""
    if sys.platform != "win32":
        return []

    stopped: List[str] = []
    for proc_name in process_names:
        try:
            extra_kwargs = {"timeout": 5} if runner is subprocess.run else {}
            res = runner(
                ["taskkill", "/F", "/IM", proc_name],
                capture_output=True,
                text=True,
                check=False,
                **extra_kwargs,
            )
            if res.returncode == 0:
                stopped.append(proc_name)
        except (OSError, subprocess.TimeoutExpired):
            continue
    return stopped


def _remove_path(path: Path, report: UninstallReport) -> None:
    """Delete a file or directory tree cleanly, recording results in report."""
    if not path.exists():
        return
    try:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        report.removed_paths.append(str(path))
    except OSError:
        report.skipped_paths.append(str(path))


def remove_build_and_cache_modules(
    base_dir: Path,
    remove_spec: bool = False,
) -> UninstallReport:
    """
    Remove previous packaged executables, build artifacts, egg/dist metadata,
    and compiled Python bytecode caches (__pycache__, .pyc, .pyo) in base_dir.
    """
    report = UninstallReport()
    base_dir = base_dir.resolve()

    # 1. Remove build/dist/executable artifacts
    for target_name in ("dist", "build", "PersonalExpenseTracker.exe"):
        _remove_path(base_dir / target_name, report)

    if remove_spec:
        _remove_path(base_dir / "PersonalExpenseTracker.spec", report)

    # 2. Remove local *.egg-info / *.dist-info directories
    for pattern in ("*.egg-info", "*.dist-info"):
        for match in base_dir.glob(pattern):
            _remove_path(match, report)

    # 3. Walk project tree for __pycache__ folders and stray .pyc/.pyo files
    for root, dirs, files in os.walk(base_dir, topdown=True):
        dirs[:] = [d for d in dirs if d not in SKIP_WALK_DIRS]
        root_path = Path(root)

        if "__pycache__" in dirs:
            cache_dir = root_path / "__pycache__"
            _remove_path(cache_dir, report)
            dirs.remove("__pycache__")

        for filename in files:
            if filename.endswith((".pyc", ".pyo")):
                _remove_path(root_path / filename, report)

    return report


def clean_pyinstaller_temp_dirs(temp_dir: Optional[Path] = None) -> UninstallReport:
    """
    Remove stale PyInstaller _MEI* extracted directories belonging to this app.
    Only deletes _MEI* directories containing app markers so unrelated apps stay safe.
    """
    report = UninstallReport()
    search_root = Path(temp_dir) if temp_dir else Path(tempfile.gettempdir())
    if not search_root.exists():
        return report

    markers = ("expense_tracker", "PersonalExpenseTracker", "import_icici_statement.py")
    for entry in search_root.iterdir():
        if not entry.is_dir() or not entry.name.startswith("_MEI"):
            continue
        if any((entry / marker).exists() for marker in markers):
            _remove_path(entry, report)

    return report


def _uninstall_matching_packages(
    normalized_targets: Iterable[str],
    python_exe: str = sys.executable,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> List[str]:
    """Uninstall any target packages currently installed in the Python environment."""
    installed = get_installed_package_names()
    to_remove = [installed[norm] for norm in normalized_targets if norm in installed]
    if not to_remove:
        return []

    cmd = [python_exe, "-m", "pip", "uninstall", "-y", *to_remove]
    res = runner(cmd, capture_output=True, text=True, check=False)
    if res.returncode == 0:
        return to_remove
    return []


def uninstall_app_packages(
    python_exe: str = sys.executable,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> List[str]:
    """Uninstall any pip-installed copies of the Expense Tracker app package itself."""
    return _uninstall_matching_packages(APP_PACKAGE_NAMES, python_exe=python_exe, runner=runner)


def uninstall_requirements_packages(
    requirements_path: Path,
    python_exe: str = sys.executable,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> List[str]:
    """Uninstall third-party dependencies listed in requirements.txt."""
    pkg_names = parse_requirements_file(requirements_path)
    normalized = [_normalize_pkg_name(p) for p in pkg_names]
    return _uninstall_matching_packages(normalized, python_exe=python_exe, runner=runner)


def remove_user_data_dir(app_data_dir: Optional[Path] = None) -> UninstallReport:
    """Remove persisted AppData database and settings directory when requested."""
    report = UninstallReport()
    if app_data_dir is None:
        if sys.platform == "win32":
            base = os.environ.get("APPDATA")
            root = Path(base) if base else (Path.home() / "AppData" / "Roaming")
            app_data_dir = root / ORG_NAME / "PersonalExpenseTracker"
        else:
            app_data_dir = Path.home() / ".local" / "share" / "PersonalExpenseTracker"

    _remove_path(app_data_dir, report)
    return report


def _merge_reports(target: UninstallReport, source: UninstallReport) -> None:
    target.stopped_processes.extend(source.stopped_processes)
    target.removed_paths.extend(source.removed_paths)
    target.uninstalled_packages.extend(source.uninstalled_packages)
    target.skipped_paths.extend(source.skipped_paths)


def uninstall_previous_modules(
    base_dir: Path,
    *,
    remove_spec: bool = False,
    uninstall_deps: bool = False,
    purge_data: bool = False,
    stop_processes: bool = True,
    clean_temp: bool = True,
    python_exe: str = sys.executable,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> UninstallReport:
    """
    Orchestrate uninstallation of previous app modules, caches, temp bundles,
    and optionally third-party pip dependencies or AppData storage.
    """
    base_dir = base_dir.resolve()
    total = UninstallReport()

    if stop_processes:
        total.stopped_processes.extend(stop_running_app_processes(runner=runner))

    total.uninstalled_packages.extend(uninstall_app_packages(python_exe=python_exe, runner=runner))
    _merge_reports(total, remove_build_and_cache_modules(base_dir, remove_spec=remove_spec))

    if clean_temp:
        _merge_reports(total, clean_pyinstaller_temp_dirs())

    if uninstall_deps:
        req_file = base_dir / "requirements.txt"
        total.uninstalled_packages.extend(
            uninstall_requirements_packages(req_file, python_exe=python_exe, runner=runner)
        )

    if purge_data:
        _merge_reports(total, remove_user_data_dir())

    return total
