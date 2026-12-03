"""
CLI entry point for uninstalling previous modules of Personal & Family Expense Tracker.
Used by Uninstall_Expense_Tracker.bat and Build_Expense_Tracker.bat.
"""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from expense_tracker.utils.uninstaller import uninstall_previous_modules


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Uninstall previous builds, cached modules, and optional packages for Personal & Family Expense Tracker."
    )
    parser.add_argument(
        "--for-build",
        action="store_true",
        help="Clean previous executable builds, caches, and any installed app package before rebuilding.",
    )
    parser.add_argument(
        "--remove-spec",
        action="store_true",
        help="Also remove PersonalExpenseTracker.spec.",
    )
    parser.add_argument(
        "--uninstall-deps",
        action="store_true",
        help="Also uninstall third-party Python packages listed in requirements.txt via pip.",
    )
    parser.add_argument(
        "--purge-data",
        action="store_true",
        help="Also delete saved AppData database and settings.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    print("Cleaning previous Expense Tracker modules and build caches...")
    report = uninstall_previous_modules(
        BASE_DIR,
        remove_spec=args.remove_spec and not args.for_build,
        uninstall_deps=args.uninstall_deps and not args.for_build,
        purge_data=args.purge_data and not args.for_build,
    )

    if report.stopped_processes:
        print(f"Stopped running processes: {', '.join(report.stopped_processes)}")
    if report.uninstalled_packages:
        print(f"Uninstalled pip packages: {', '.join(report.uninstalled_packages)}")
    print(f"Removed {len(report.removed_paths)} previous module/build/cache item(s).")
    for item in report.removed_paths:
        print(f"  - {item}")

    if report.skipped_paths:
        print(f"Skipped {len(report.skipped_paths)} locked/in-use item(s):")
        for item in report.skipped_paths:
            print(f"  ! {item}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
