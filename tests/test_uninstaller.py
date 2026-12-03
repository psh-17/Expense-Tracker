"""Unit tests for the app uninstaller and build cleanup module."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from expense_tracker.utils import uninstaller


class TestUninstaller(unittest.TestCase):
    def test_remove_build_and_cache_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Create build/dist/exe/egg-info and source/cache files
            (root / "dist" / "old").mkdir(parents=True)
            (root / "dist" / "old" / "old.exe").write_text("bin")
            (root / "build" / "temp").mkdir(parents=True)
            (root / "PersonalExpenseTracker.exe").write_text("exe")
            (root / "PersonalExpenseTracker.spec").write_text("spec")
            (root / "expense_tracker.egg-info").mkdir()
            (root / "expense_tracker" / "__pycache__").mkdir(parents=True)
            (root / "expense_tracker" / "__pycache__" / "mod.cpython-312.pyc").write_text("pyc")
            (root / "expense_tracker" / "mod.py").write_text("print('keep')")
            (root / "stale.pyc").write_text("pyc")
            # Untouched .venv cache
            (root / ".venv" / "lib" / "__pycache__").mkdir(parents=True)
            (root / ".venv" / "lib" / "__pycache__" / "keep.pyc").write_text("keep")

            report = uninstaller.remove_build_and_cache_modules(root, remove_spec=False)

            self.assertFalse((root / "dist").exists())
            self.assertFalse((root / "build").exists())
            self.assertFalse((root / "PersonalExpenseTracker.exe").exists())
            self.assertFalse((root / "expense_tracker.egg-info").exists())
            self.assertFalse((root / "expense_tracker" / "__pycache__").exists())
            self.assertFalse((root / "stale.pyc").exists())
            # Source, spec, and venv preserved
            self.assertTrue((root / "expense_tracker" / "mod.py").exists())
            self.assertTrue((root / "PersonalExpenseTracker.spec").exists())
            self.assertTrue((root / ".venv" / "lib" / "__pycache__" / "keep.pyc").exists())
            self.assertGreaterEqual(len(report.removed_paths), 6)

            # remove_spec=True deletes .spec
            uninstaller.remove_build_and_cache_modules(root, remove_spec=True)
            self.assertFalse((root / "PersonalExpenseTracker.spec").exists())

    def test_clean_pyinstaller_temp_dirs_only_removes_app_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            app_mei = temp_root / "_MEI12345"
            (app_mei / "expense_tracker").mkdir(parents=True)
            other_mei = temp_root / "_MEI99999"
            (other_mei / "some_other_app").mkdir(parents=True)

            report = uninstaller.clean_pyinstaller_temp_dirs(temp_root)

            self.assertFalse(app_mei.exists())
            self.assertTrue(other_mei.exists())
            self.assertEqual(report.removed_paths, [str(app_mei)])

    def test_parse_requirements_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            req = Path(tmp) / "requirements.txt"
            req.write_text(
                "# Comment line\n"
                "PySide6>=6.6.0\n"
                "matplotlib[qt]>=3.8.0; platform_system == 'Windows'\n"
                "openpyxl==3.1.2 # inline comment\n"
                "-r other.txt\n"
                "\n",
                encoding="utf-8",
            )
            parsed = uninstaller.parse_requirements_file(req)
            self.assertEqual(parsed, ["PySide6", "matplotlib", "openpyxl"])

    def test_uninstall_previous_modules_orchestration_and_deps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dist").mkdir()
            (root / "requirements.txt").write_text("PySide6>=6.6.0\nopenpyxl>=3.1.2\n", encoding="utf-8")

            recorded_cmds = []

            def fake_runner(cmd, capture_output=True, text=True, check=False):
                recorded_cmds.append(cmd)
                return subprocess.CompletedProcess(cmd, returncode=0, stdout="", stderr="")

            fake_installed = {
                "expense-tracker": "expense-tracker",
                "pyside6": "PySide6",
                "openpyxl": "openpyxl",
            }

            with patch.object(uninstaller, "get_installed_package_names", return_value=fake_installed), \
                 patch.object(uninstaller, "clean_pyinstaller_temp_dirs", return_value=uninstaller.UninstallReport()):
                report = uninstaller.uninstall_previous_modules(
                    root,
                    uninstall_deps=True,
                    stop_processes=True,
                    runner=fake_runner,
                )

            self.assertFalse((root / "dist").exists())
            self.assertIn("expense-tracker", report.uninstalled_packages)
            self.assertIn("PySide6", report.uninstalled_packages)
            self.assertIn("openpyxl", report.uninstalled_packages)
            self.assertTrue(any("pip" in cmd and "uninstall" in cmd for cmd in recorded_cmds))


if __name__ == "__main__":
    unittest.main()
