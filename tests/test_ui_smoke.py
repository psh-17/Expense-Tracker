"""
Smoke test for Qt UI components and navigation using offscreen QPA platform.
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

# Ensure offscreen rendering for headless test run
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.main_window import MainWindow


class TestUISmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_ui.db"
        self.db = DatabaseManager(self.db_path)
        self.service = LedgerService(self.db)

        # Seed sample data
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=220.0,
            transaction_type="Credit",
            purpose="Test Bonus",
            payment_type="Personal",
            category="Salary & Income",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-02",
            amount=500.0,
            transaction_type="Debit",
            purpose="Test Groceries",
            payment_type="Family",
            category="Groceries",
        ))

        self.window = MainWindow(self.service)

    def tearDown(self):
        self.window.close()
        self.temp_dir.cleanup()

    def test_window_initialization(self):
        self.assertIsNotNone(self.window)
        self.assertEqual(self.window.stack.count(), 7)
        self.assertEqual(self.window.stack.currentIndex(), 0)

    def test_navigation_across_all_tabs(self):
        # Dashboard
        self.window.navigate_by_name("dashboard")
        self.assertEqual(self.window.stack.currentIndex(), 0)

        # Calendar
        self.window.navigate_by_name("calendar")
        self.assertEqual(self.window.stack.currentIndex(), 1)

        # Transactions
        self.window.navigate_by_name("transactions")
        self.assertEqual(self.window.stack.currentIndex(), 2)
        self.assertEqual(self.window.view_transactions.table.rowCount(), 2)

        # Cash Wallet
        self.window.navigate_by_name("cash")
        self.assertEqual(self.window.stack.currentIndex(), 6)

        # Add Tx
        self.window.navigate_by_name("add_tx")
        self.assertEqual(self.window.stack.currentIndex(), 3)

        # Analytics
        self.window.navigate_by_name("analytics")
        self.assertEqual(self.window.stack.currentIndex(), 4)

        # Settings
        self.window.navigate_by_name("settings")
        self.assertEqual(self.window.stack.currentIndex(), 5)

    @patch.object(QMessageBox, "information")
    @patch.object(QMessageBox, "warning")
    def test_add_transaction_via_form(self, mock_warn, mock_info):
        mock_info.return_value = QMessageBox.Ok
        mock_warn.return_value = QMessageBox.Ok

        self.window.navigate_by_name("add_tx")
        view = self.window.view_add_tx
        view.amount_input.setValue(750.0)
        view.purpose_input.setText("Movie Night")
        view.type_combo.setCurrentText("Debit")
        view.payment_type_combo.setCurrentText("Grandparent's Family")
        view.category_combo.setCurrentText("Entertainment")
        view._on_submit()

        # Check that it saved and ledger has 3 items
        ledger, cur = self.service.calculate_ledger()
        self.assertEqual(len(ledger), 3)
        self.assertEqual(ledger[2].amount, 750.0)
        self.assertEqual(ledger[2].payment_type, "Grandparent's Family")
        self.assertEqual(ledger[2].category, "Entertainment")
        self.assertEqual(ledger[2].net_balance, 10580.0 + 220.0 - 500.0 - 750.0)

    def test_theme_toggle(self):
        self.window.navigate_by_name("settings")
        self.window.view_settings._set_theme("dark")
        settings = self.service.get_settings()
        self.assertEqual(settings.theme, "dark")
        self.assertIn("#1E293B", self.window.styleSheet())

        self.window.view_settings._set_theme("light")
        settings2 = self.service.get_settings()
        self.assertEqual(settings2.theme, "light")
        self.assertIn("#F8FAFC", self.window.styleSheet())

    def test_edit_dialog_loads_payment_type_and_category(self):
        from expense_tracker.ui.components.edit_dialog import EditTransactionDialog
        dlg = EditTransactionDialog(2, self.service, self.window)
        self.assertEqual(dlg.payment_type_combo.currentText(), "Family")
        self.assertEqual(dlg.category_combo.currentText(), "Groceries")
        self.assertIsNotNone(dlg.btn_add_category)
        dlg.payment_type_combo.setCurrentText("Grandparent's Family")
        dlg.category_combo.setCurrentText("Banking")
        dlg._on_save()
        updated = self.service.get_transaction(2)
        self.assertEqual(updated.payment_type, "Grandparent's Family")
        self.assertEqual(updated.category, "Banking")
        dlg.close()

    @patch.object(QMessageBox, "information")
    def test_add_custom_category_via_settings_and_sync_dropdowns(self, mock_info):
        mock_info.return_value = QMessageBox.Ok

        self.window.navigate_by_name("settings")
        settings_view = self.window.view_settings
        settings_view.input_new_category.setText("Travel")
        settings_view._add_category()

        # Verify category synced to Add Transaction and Transactions filter dropdowns
        self.window.navigate_by_name("add_tx")
        self.assertGreaterEqual(self.window.view_add_tx.category_combo.findText("Travel"), 0)

        self.window.navigate_by_name("transactions")
        self.assertGreaterEqual(self.window.view_transactions.filter_category.findText("Travel"), 0)

        # Verify AddCategoryDialog directly
        from expense_tracker.ui.components.category_helper import AddCategoryDialog
        dlg = AddCategoryDialog(self.service, self.window)
        dlg.name_input.setText("Fitness")
        dlg._on_add()
        self.assertEqual(dlg.created_category, "Fitness")
        self.assertIn("Fitness", self.service.get_categories())
        dlg.close()

    @patch.object(QMessageBox, "information")
    @patch.object(QMessageBox, "question")
    def test_multi_select_transactions_and_bulk_actions(self, mock_question, mock_info):
        mock_question.return_value = QMessageBox.Yes
        mock_info.return_value = QMessageBox.Ok

        self.window.navigate_by_name("transactions")
        tv = self.window.view_transactions
        self.assertEqual(tv.table.rowCount(), 2)
        self.assertTrue(tv.bulk_bar.isHidden())

        # Check both rows via checkboxes
        tv.table.item(0, 0).setCheckState(Qt.Checked)
        tv.table.item(1, 0).setCheckState(Qt.Checked)
        self.assertEqual(len(tv.selected_tx_ids), 2)
        self.assertFalse(tv.bulk_bar.isHidden())
        self.assertIn("2 selected", tv.lbl_bulk_summary.text())

        # Bulk update via BulkUpdateDialog
        from expense_tracker.ui.components.bulk_actions import BulkUpdateDialog
        dlg = BulkUpdateDialog(list(tv.selected_tx_ids), self.service, self.window)
        dlg.payment_type_combo.setCurrentText("Grandparent's Family")
        dlg.category_combo.setCurrentText("Entertainment")
        dlg._on_apply()
        dlg.close()
        tv.refresh()
        for tx in self.service.calculate_ledger()[0]:
            self.assertEqual(tx.payment_type, "Grandparent's Family")
            self.assertEqual(tx.category, "Entertainment")

        # Bulk delete selected
        tv._on_bulk_delete()
        ledger_after, _ = self.service.calculate_ledger()
        self.assertEqual(len(ledger_after), 0)
        self.assertTrue(tv.bulk_bar.isHidden())

    def test_multi_select_in_calendar_day_inspector(self):
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-01",
            amount=100.0,
            transaction_type="Debit",
            purpose="Coffee",
            payment_type="Personal",
            category="Food",
        ))
        self.window.navigate_by_name("calendar")
        cv = self.window.view_calendar
        cv.current_year = 2026
        cv.current_month = 11
        cv.selected_date_str = "2026-11-01"
        cv.refresh()

        self.assertEqual(cv.day_table.rowCount(), 2)
        self.assertTrue(cv.day_bulk_bar.isHidden())
        cv._toggle_day_select_all(True)
        self.assertEqual(len(cv.selected_day_tx_ids), 2)
        self.assertFalse(cv.day_bulk_bar.isHidden())
        cv._clear_day_selection()
        self.assertEqual(len(cv.selected_day_tx_ids), 0)
        self.assertTrue(cv.day_bulk_bar.isHidden())

    @patch.object(QMessageBox, "information")
    def test_first_transaction_previous_balance_ui(self, mock_info):
        mock_info.return_value = QMessageBox.Ok

        # Empty the database so next entry is the first transaction
        existing_ids = [t.transaction_id for t in self.service.calculate_ledger()[0]]
        self.service.delete_transactions_bulk(existing_ids)

        self.window.navigate_by_name("add_tx")
        view = self.window.view_add_tx
        self.assertFalse(view.prev_balance_input.isHidden())
        view.prev_balance_input.setValue(7500.0)
        view.amount_input.setValue(500.0)
        view.purpose_input.setText("First Expense")
        view.type_combo.setCurrentText("Debit")
        view.payment_type_combo.setCurrentText("Personal")
        view.category_combo.setCurrentText("Food")
        view._on_submit()

        self.assertEqual(self.service.get_settings().initial_balance, 7500.0)
        ledger, cur_bal = self.service.calculate_ledger()
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0].previous_balance, 7500.0)
        self.assertEqual(ledger[0].net_balance, 7000.0)
        self.assertEqual(cur_bal, 7000.0)

        # On subsequent entry, prev_balance_input is hidden
        self.window.navigate_by_name("add_tx")
        self.assertTrue(view.prev_balance_input.isHidden())

    def test_analytics_payment_type_credits_debits_tab(self):
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-03",
            amount=900.0,
            transaction_type="Debit",
            purpose="Apollo Pharmacy",
            payment_type="Grandparent's Family",
            category="Healthcare",
        ))
        self.window.navigate_by_name("analytics")
        av = self.window.view_analytics
        self.assertEqual(av.tabs.count(), 6)
        av.tabs.setCurrentWidget(av.tab_payment_comparison)
        self.assertEqual(av.payment_breakdown_table.rowCount(), 3)
        self.assertEqual(av.payment_breakdown_table.item(0, 0).text(), "Personal")
        self.assertEqual(av.payment_breakdown_table.item(1, 0).text(), "Family")
        self.assertEqual(av.payment_breakdown_table.item(2, 0).text(), "Grandparent's Family")

    def test_cash_wallet_calendar_filter_and_analytics_integration(self):
        from PySide6.QtCore import QDate

        # 1. Record a Cash expense on 2026-11-01 (same day as Account Bonus tx #1) via CashView
        self.window.navigate_by_name("cash")
        cash_view = self.window.view_cash
        cash_view.spin_cash_initial.setValue(2000.0)
        cash_view._on_save_cash_initial()
        cash_view.date_edit.setDate(QDate(2026, 11, 1))
        cash_view.type_combo.setCurrentText("Debit")
        cash_view.amount_input.setValue(350.0)
        cash_view.purpose_input.setText("Cash Snacks")
        cash_view.category_combo.setCurrentText("Food")
        cash_view._on_add_cash_entry()

        self.assertEqual(cash_view.table.rowCount(), 1)
        self.assertEqual(self.service.calculate_ledger(source="Cash")[1], 1650.0)

        # 2. Calendar source filter switches between All (Account + Cash), Account, and Cash
        self.window.navigate_by_name("calendar")
        cv = self.window.view_calendar
        cv.current_year = 2026
        cv.current_month = 11
        cv.selected_date_str = "2026-11-01"
        cv.refresh()

        self.assertEqual(cv.day_table.rowCount(), 2)  # Account Bonus + Cash Snacks

        cv.combo_source.setCurrentIndex(cv.combo_source.findData("Account"))
        self.assertEqual(cv.day_table.rowCount(), 1)

        cv.combo_source.setCurrentIndex(cv.combo_source.findData("Cash"))
        self.assertEqual(cv.day_table.rowCount(), 1)
        self.assertIn("Cash", cv.day_table.item(0, 1).text())

        # 3. Analytics integrates Cash into combined stats & Account vs Cash tab
        self.window.navigate_by_name("analytics")
        av = self.window.view_analytics
        av.tabs.setCurrentWidget(av.tab_source_comparison)
        self.assertEqual(av.source_breakdown_table.rowCount(), 2)
        self.assertEqual(av.source_breakdown_table.item(0, 0).text(), "Bank Account")
        self.assertEqual(av.source_breakdown_table.item(1, 0).text(), "Cash Wallet")
        self.assertIn("500.00", av.source_breakdown_table.item(0, 3).text())
        self.assertIn("350.00", av.source_breakdown_table.item(1, 3).text())

    def test_analytics_monthly_yearly_modes_and_stats_below_filter(self):
        self.service.add_transaction(Transaction(
            transaction_date="2025-12-10", amount=3000.0, transaction_type="Credit",
            purpose="Year 2025 Credit", payment_type="Personal", category="Salary & Income", source="Account",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-15", amount=800.0, transaction_type="Debit",
            purpose="Oct Cash Expense", payment_type="Personal", category="Food", source="Cash",
        ))

        self.window.navigate_by_name("analytics")
        av = self.window.view_analytics

        # Complete Analytics page wraps inside page_scroll and stats row sits directly below filter card
        self.assertEqual(av.layout().indexOf(av.page_scroll), 0)
        self.assertEqual(av.page_layout.indexOf(av.stats_row_widget), 2)
        self.assertTrue(av.card_stat_income.property("compactCard"))
        self.assertLessEqual(av.card_stat_income.maximumHeight(), 85)
        self.assertFalse(av.stats_row_widget.isHidden())
        self.assertIn("3,220.00", av.card_stat_income.value_label.text())
        self.assertIn("1,300.00", av.card_stat_expenses.value_label.text())

        # Monthly mode: switch to 2026-10 -> shows only Oct's ₹800 expense
        av.combo_period_mode.setCurrentIndex(av.combo_period_mode.findData("monthly"))
        oct_idx = av.combo_period_value.findData("2026-10")
        self.assertGreaterEqual(oct_idx, 0)
        av.combo_period_value.setCurrentIndex(oct_idx)
        self.assertIn("0.00", av.card_stat_income.value_label.text())
        self.assertIn("800.00", av.card_stat_expenses.value_label.text())

        # Yearly mode: Year 2025 -> shows ₹3,000 income and ₹0 expenses
        av.combo_period_mode.setCurrentIndex(av.combo_period_mode.findData("yearly"))
        y2025_idx = av.combo_period_value.findData("2025")
        self.assertGreaterEqual(y2025_idx, 0)
        av.combo_period_value.setCurrentIndex(y2025_idx)
        self.assertIn("3,000.00", av.card_stat_income.value_label.text())
        self.assertIn("0.00", av.card_stat_expenses.value_label.text())

        # All Years comparison
        all_y_idx = av.combo_period_value.findData("all_years")
        self.assertGreaterEqual(all_y_idx, 0)
        av.combo_period_value.setCurrentIndex(all_y_idx)
        self.assertEqual(av._cached_analytics_data["months"], ["2025", "2026"])

    def test_analytics_detailed_tables_and_summary_cards(self):
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-05", amount=1500.0, transaction_type="Credit",
            purpose="Freelance", payment_type="Personal", category="Salary & Income", source="Account",
        ))
        self.service.add_transaction(Transaction(
            transaction_date="2026-10-12", amount=300.0, transaction_type="Debit",
            purpose="Coffee & Snacks", payment_type="Personal", category="Food", source="Account",
        ))

        self.window.navigate_by_name("analytics")
        av = self.window.view_analytics

        # Tab 1: Overview period breakdown table (2026-10, 2026-11 + Total / Overall)
        av.tabs.setCurrentWidget(av.tab_overview)
        self.assertEqual(av.overview_period_table.rowCount(), 3)
        self.assertEqual(av.overview_period_table.item(2, 0).text(), "Total / Overall")

        # Tab 3: Category breakdown ledger table (sorted descending: Groceries 500 > Food 300)
        av.tabs.setCurrentWidget(av.tab_categories)
        self.assertEqual(av.category_breakdown_table.rowCount(), 2)
        self.assertEqual(av.category_breakdown_table.item(0, 0).text(), "Groceries")
        self.assertEqual(av.category_breakdown_table.item(1, 0).text(), "Food")

        # Tab 4: Balance trajectory KPI milestone cards (initial=10580 + 1500 - 300 + 220 - 500 = 11500)
        av.tabs.setCurrentWidget(av.tab_balance)
        self.assertIn("10,580.00", av.card_bal_start.value_label.text())
        self.assertIn("12,080.00", av.card_bal_peak.value_label.text())
        self.assertIn("11,500.00", av.card_bal_end.value_label.text())

        # Tab 5: Expense & Credit Trend KPI cards
        av.tabs.setCurrentWidget(av.tab_trends)
        self.assertIn("400.00", av.card_trend_avg_exp.value_label.text())
        self.assertIn("860.00", av.card_trend_avg_inc.value_label.text())

    def test_app_icon_resolution_and_frozen_app_id(self):
        from PySide6.QtCore import QSize
        from expense_tracker.config import get_app_icon_paths
        from expense_tracker.utils.icon_generator import build_app_qicon
        import main as app_main

        ico_path, png_path = get_app_icon_paths()
        self.assertIsNotNone(ico_path)
        self.assertTrue(ico_path.exists())
        self.assertIsNotNone(png_path)
        self.assertTrue(png_path.exists())

        icon = build_app_qicon()
        self.assertFalse(icon.isNull())
        sizes = icon.availableSizes()
        self.assertIn(QSize(16, 16), sizes)
        self.assertIn(QSize(32, 32), sizes)
        self.assertIn(QSize(256, 256), sizes)
        self.assertFalse(self.window.windowIcon().isNull())

        # Verify frozen mode resolves _MEIPASS assets/expense_tracker.ico and skips custom AppID override
        fake_bundle = Path(self.temp_dir.name) / "meipass"
        (fake_bundle / "assets").mkdir(parents=True)
        fake_ico = fake_bundle / "assets" / "expense_tracker.ico"
        fake_ico.write_bytes(ico_path.read_bytes())

        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(fake_bundle), create=True):
            frozen_ico, _ = get_app_icon_paths()
            self.assertEqual(frozen_ico, fake_ico)
            with patch("ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID", create=True) as mock_appid:
                app_main.set_windows_app_user_model_id()
                mock_appid.assert_not_called()

    def test_win32_taskbar_icon_binding_sets_64bit_types_and_class_icons(self):
        import ctypes
        from ctypes import wintypes
        from expense_tracker.utils.icon_generator import apply_win32_window_icons

        if sys.platform != "win32":
            return

        user32 = ctypes.windll.user32
        # Offscreen Qt window ID is not a real Win32 HWND; IsWindow guard must return False cleanly
        self.assertFalse(apply_win32_window_icons(0))

        # Create a real hidden native Win32 window to verify WM_SETICON + GCLP_HICON binding
        hwnd = user32.CreateWindowExW(0, "STATIC", "IconTest", 0, 0, 0, 10, 10, 0, 0, 0, None)
        self.assertTrue(hwnd)
        try:
            self.assertTrue(apply_win32_window_icons(hwnd))
            self.assertIs(user32.LoadImageW.restype, wintypes.HANDLE)
            WM_GETICON = 0x007F
            big = user32.SendMessageW(hwnd, WM_GETICON, 1, 0)
            small = user32.SendMessageW(hwnd, WM_GETICON, 0, 0)
            self.assertTrue(big)
            self.assertTrue(small)
            get_class_long = getattr(user32, "GetClassLongPtrW", None) or getattr(user32, "GetClassLongW", None)
            if get_class_long is not None:
                get_class_long.argtypes = [wintypes.HWND, ctypes.c_int]
                get_class_long.restype = ctypes.c_size_t
                self.assertEqual(get_class_long(hwnd, -14), big)
                self.assertEqual(get_class_long(hwnd, -34), small)
        finally:
            user32.DestroyWindow(hwnd)

    def test_transactions_sort_by_amount_compact_and_visible_name(self):
        self.service.add_transaction(Transaction(
            transaction_date="2026-11-05", amount=1800.0, transaction_type="Credit",
            purpose="Freelance Web Consultation Payout", payment_type="Personal", category="Salary & Income",
        ))
        self.window.resize(1000, 680)
        self.window.navigate_by_name("transactions")
        tv = self.window.view_transactions

        # Verify sort by amount options exist and reorder rows properly
        idx_desc = tv.filter_sort.findText("Sort by Amount (High to Low)")
        idx_asc = tv.filter_sort.findText("Sort by Amount (Low to High)")
        self.assertGreaterEqual(idx_desc, 0)
        self.assertGreaterEqual(idx_asc, 0)

        tv.filter_sort.setCurrentIndex(idx_desc)
        self.assertEqual(tv.table.rowCount(), 3)
        self.assertIn("Freelance Web Consultation Payout", tv.table.item(0, 5).text())
        self.assertIn("220.00", tv.table.item(2, 3).text())

        tv.filter_sort.setCurrentIndex(idx_asc)
        self.assertIn("220.00", tv.table.item(0, 3).text())
        self.assertIn("Freelance Web Consultation Payout", tv.table.item(2, 5).text())

        # Summary strip displays filtered credits/debits and Purpose column stays >= 200px, Date >= 110px
        self.assertIn("2,020.00", tv.lbl_summary_credits.text())
        self.assertIn("500.00", tv.lbl_summary_debits.text())
        self.assertGreaterEqual(tv.table.columnWidth(2), 110)
        self.assertGreaterEqual(tv.table.columnWidth(5), 200)
        self.assertLessEqual(tv.table.verticalHeader().defaultSectionSize(), 36)

        # Hover tooltip/row uses black text on white background and restored pencil/trash labels in col 11
        self.assertIn("background-color: #FFFFFF", tv.table.styleSheet())
        self.assertIn("color: #000000", tv.table.styleSheet())
        from PySide6.QtWidgets import QPushButton
        action_btns = tv.table.cellWidget(0, 11).findChildren(QPushButton)
        self.assertEqual([b.text() for b in action_btns], ["✏️ Edit", "🗑️ Delete"])
        self.assertIn("Account", tv.table.item(0, 6).text())

        # Filter by amount range (between 400 and 1000 -> only ₹500 row)
        tv.min_amount_input.setText("400")
        tv.max_amount_input.setText("1000")
        self.assertEqual(tv.table.rowCount(), 1)
        self.assertIn("500.00", tv.table.item(0, 3).text())

        tv._reset_filters()
        self.assertEqual(tv.min_amount_input.text(), "")
        self.assertEqual(tv.max_amount_input.text(), "")
        self.assertEqual(tv.table.rowCount(), 3)

        # Monthly, Yearly, and Source (Account vs Cash) filtering in Transactions
        self.service.add_transaction(Transaction(
            transaction_date="2025-12-20", amount=420.0, transaction_type="Debit",
            purpose="Cash Tea & Snacks", payment_type="Personal", category="Food", source="Cash",
        ))
        tv.refresh()
        self.assertEqual(tv.table.rowCount(), 4)
        tv.filter_source.setCurrentIndex(tv.filter_source.findData("Cash"))
        self.assertEqual(tv.table.rowCount(), 1)
        self.assertIn("Cash", tv.table.item(0, 6).text())
        tv.filter_source.setCurrentIndex(tv.filter_source.findData("All"))

        tv.btn_mode_monthly.click()
        self.assertFalse(tv.combo_period_value.isHidden())
        idx_2025_12 = tv.combo_period_value.findData("2025-12")
        self.assertGreaterEqual(idx_2025_12, 0)
        tv.combo_period_value.setCurrentIndex(idx_2025_12)
        self.assertEqual(tv.table.rowCount(), 1)
        self.assertIn("Cash Tea & Snacks", tv.table.item(0, 5).text())

        tv.btn_mode_yearly.click()
        idx_2026 = tv.combo_period_value.findData("2026")
        self.assertGreaterEqual(idx_2026, 0)
        tv.combo_period_value.setCurrentIndex(idx_2026)
        self.assertEqual(tv.table.rowCount(), 3)

        # Analytics quick-access Monthly button selects Monthly mode visibly
        self.window.navigate_by_name("analytics")
        av = self.window.view_analytics
        av.btn_mode_monthly.click()
        self.assertEqual(av.combo_period_mode.currentData(), "monthly")
        self.assertFalse(av.combo_period_value.isHidden())


if __name__ == "__main__":
    unittest.main()
