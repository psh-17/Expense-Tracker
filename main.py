"""
Application Entry Point for Personal & Family Expense Tracker.
Handles DPI scaling, Windows taskbar AppID, database initialization,
and application lifecycle.
"""

import os
import sys
from pathlib import Path

# Add project root to sys.path so modules import reliably in both dev and packaged modes
CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from expense_tracker.config import APP_ID, APP_NAME, DEFAULT_INITIAL_BALANCE
from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.main_window import MainWindow
from expense_tracker.utils.categorizer import infer_category_from_text
from expense_tracker.utils.icon_generator import build_app_qicon


def set_windows_app_user_model_id():
    """
    In dev mode (python.exe), set an explicit AppUserModelID so the Windows taskbar
    separates the window from python.exe. In frozen .exe builds, keep Windows' native
    exe AppID so the taskbar binds directly to the executable's embedded icon.
    """
    if sys.platform == "win32" and not getattr(sys, "frozen", False):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def seed_sample_data_if_empty(ledger_service: LedgerService):
    """
    On initial run, if the database has zero transactions, seed the 57 bank statement
    transactions from Pingali Sai Harshith's ICICI statement with Initial Balance ₹10,580.42.
    """
    txs = ledger_service.db.get_all_raw_transactions()
    if not txs:
        from import_icici_statement import ICICI_TRANSACTIONS
        ledger_service.update_initial_balance(10580.42)
        for item in ICICI_TRANSACTIONS:
            ledger_service.add_transaction(Transaction(
                transaction_date=item["date"],
                amount=item["amount"],
                transaction_type=item["type"],
                purpose=item["desc"],
                payment_type=item["cat"],
                category=infer_category_from_text(item["desc"], item["type"]),
            ))


def main():
    # Set Windows App ID
    set_windows_app_user_model_id()

    # Initialize Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("ExpenseTracker")
    app.setApplicationDisplayName(APP_NAME)

    # Set Multi-Resolution Application Icon
    app_icon = build_app_qicon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    try:
        # Initialize Database in persistent AppData
        db_mgr = DatabaseManager()
        ledger_service = LedgerService(db_mgr)

        # Seed sample transactions on first run
        seed_sample_data_if_empty(ledger_service)

        # Create and display Main Window
        window = MainWindow(ledger_service)
        window.show()

        sys.exit(app.exec())
    except Exception as e:
        QMessageBox.critical(
            None,
            "Application Error",
            f"An unexpected error occurred while starting the application:\n\n{str(e)}",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()

