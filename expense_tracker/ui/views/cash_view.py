"""
Dedicated Cash Wallet & Cash Expenses management view.
Allows recording Cash In (Credits) and Cash Out (Debits), setting Cash Opening Balance,
filtering, multi-select bulk updates/deletes, and exporting cash ledgers independently
from Bank Account statements while feeding Cash data into Analytics & Calendar.
"""

from pathlib import Path
from typing import List, Optional, Set

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.config import (
    DEFAULT_CATEGORY,
    DEFAULT_PAYMENT_TYPE,
    PAYMENT_TYPES,
    SOURCE_CASH,
)
from expense_tracker.models.transaction import AppSettings, Transaction
from expense_tracker.services.export_service import ExportService
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.bulk_actions import (
    BulkUpdateDialog,
    confirm_and_delete_transactions,
    format_selection_summary,
)
from expense_tracker.ui.components.category_helper import prompt_and_add_category, reload_category_combo
from expense_tracker.ui.components.edit_dialog import EditTransactionDialog
from expense_tracker.ui.components.formatters import format_currency, format_display_date
from expense_tracker.ui.components.stat_card import StatCard


class CashView(QWidget):
    """
    Separate Cash Expenses & Cash-in-Hand management section.
    """

    data_changed = Signal()
    categories_changed = Signal()

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self.all_filtered_records: List[Transaction] = []
        self.selected_tx_ids: Set[int] = set()
        self._populating_table = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 22, 28, 22)
        main_layout.setSpacing(14)

        # 1. Header Row + Opening Balance Control + Export
        top_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        lbl_title = QLabel("💵 Cash Wallet & Expenses")
        lbl_title.setProperty("class", "page-title")
        lbl_sub = QLabel("Track cash-in-hand, daily cash expenses, and cash receipts separately from your bank ledger.")
        lbl_sub.setProperty("class", "page-subtitle")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        top_layout.addLayout(title_box)
        top_layout.addStretch()

        lbl_open = QLabel("Cash Opening Balance:")
        lbl_open.setProperty("class", "filter-label")
        self.spin_cash_initial = QDoubleSpinBox()
        self.spin_cash_initial.setRange(-999999999.99, 999999999.99)
        self.spin_cash_initial.setDecimals(2)
        self.spin_cash_initial.setPrefix("₹ ")
        self.spin_cash_initial.setFixedWidth(155)

        self.btn_save_cash_initial = QPushButton("Update Balance")
        self.btn_save_cash_initial.setProperty("class", "btn-secondary")
        self.btn_save_cash_initial.setCursor(Qt.PointingHandCursor)
        self.btn_save_cash_initial.clicked.connect(self._on_save_cash_initial)

        btn_export = QPushButton("📤 Export Cash Ledger")
        btn_export.setProperty("class", "btn-secondary")
        btn_export.setCursor(Qt.PointingHandCursor)
        btn_export.clicked.connect(self._export_cash_ledger)

        top_layout.addWidget(lbl_open)
        top_layout.addWidget(self.spin_cash_initial)
        top_layout.addWidget(self.btn_save_cash_initial)
        top_layout.addWidget(btn_export)
        main_layout.addLayout(top_layout)

        # 2. Cash KPI Row (4 Cards)
        kpi_layout = QHBoxLayout()
        kpi_layout.setSpacing(12)

        self.card_opening = StatCard("Cash Opening", "₹0.00", "Starting cash in hand", color_theme="balance")
        self.card_credits = StatCard("Cash Added", "₹0.00", "Cash receipts / ATM", color_theme="credit")
        self.card_debits = StatCard("Cash Spent", "₹0.00", "Total cash expenses", color_theme="debit")
        self.card_balance = StatCard(
            "Cash in Hand", "₹0.00", "Current cash balance", color_theme="balance", is_prominent=True
        )

        kpi_layout.addWidget(self.card_opening)
        kpi_layout.addWidget(self.card_credits)
        kpi_layout.addWidget(self.card_debits)
        kpi_layout.addWidget(self.card_balance)
        main_layout.addLayout(kpi_layout)

        # 3. Quick Add Cash Entry Card
        entry_card = QFrame()
        entry_card.setProperty("class", "stat-card")
        entry_grid = QGridLayout(entry_card)
        entry_grid.setContentsMargins(14, 12, 14, 12)
        entry_grid.setSpacing(10)

        def _lbl(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setProperty("class", "filter-label")
            return lbl

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())

        self.type_combo = QComboBox()
        self.type_combo.setView(QListView(self.type_combo))
        self.type_combo.addItems(["Debit", "Credit"])

        self.amount_input = QDoubleSpinBox()
        self.amount_input.setRange(0.01, 999999999.99)
        self.amount_input.setDecimals(2)
        self.amount_input.setPrefix("₹ ")
        self.amount_input.setValue(0.0)

        self.purpose_input = QLineEdit()
        self.purpose_input.setPlaceholderText("e.g., Auto Rickshaw, Tea/Snacks, Fresh Vegetables, ATM Cash Withdrawal")

        self.payment_type_combo = QComboBox()
        self.payment_type_combo.setView(QListView(self.payment_type_combo))
        self.payment_type_combo.addItems(PAYMENT_TYPES)
        self.payment_type_combo.setCurrentText(DEFAULT_PAYMENT_TYPE)

        self.category_combo = QComboBox()
        self.category_combo.setView(QListView(self.category_combo))
        reload_category_combo(self.category_combo, self.ledger_service.get_categories(), preferred=DEFAULT_CATEGORY)

        self.btn_add_cat = QPushButton("➕")
        self.btn_add_cat.setProperty("class", "btn-secondary")
        self.btn_add_cat.setFixedWidth(36)
        self.btn_add_cat.setToolTip("Add a new custom category")
        self.btn_add_cat.setCursor(Qt.PointingHandCursor)
        self.btn_add_cat.clicked.connect(self._on_add_category_clicked)

        self.btn_add_cash = QPushButton("➕ Record Cash Entry")
        self.btn_add_cash.setProperty("class", "btn-primary")
        self.btn_add_cash.setCursor(Qt.PointingHandCursor)
        self.btn_add_cash.clicked.connect(self._on_add_cash_entry)

        # Row 0: Date | Type | Amount | Type of Payment
        entry_grid.addWidget(_lbl("Date:"), 0, 0)
        entry_grid.addWidget(self.date_edit, 0, 1)
        entry_grid.addWidget(_lbl("Type:"), 0, 2)
        entry_grid.addWidget(self.type_combo, 0, 3)
        entry_grid.addWidget(_lbl("Amount:"), 0, 4)
        entry_grid.addWidget(self.amount_input, 0, 5)
        entry_grid.addWidget(_lbl("Payment Type:"), 0, 6)
        entry_grid.addWidget(self.payment_type_combo, 0, 7)

        # Row 1: Purpose | Category + Add Category | Submit Button
        entry_grid.addWidget(_lbl("Purpose:"), 1, 0)
        entry_grid.addWidget(self.purpose_input, 1, 1, 1, 3)
        entry_grid.addWidget(_lbl("Category:"), 1, 4)
        cat_box = QHBoxLayout()
        cat_box.setSpacing(6)
        cat_box.addWidget(self.category_combo, stretch=1)
        cat_box.addWidget(self.btn_add_cat)
        entry_grid.addLayout(cat_box, 1, 5, 1, 2)
        entry_grid.addWidget(self.btn_add_cash, 1, 7)

        entry_grid.setColumnStretch(1, 1)
        entry_grid.setColumnStretch(3, 1)
        entry_grid.setColumnStretch(5, 1)
        entry_grid.setColumnStretch(7, 1)
        main_layout.addWidget(entry_card)

        # 4. Filters Row + Bulk Selection Bar
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search cash expenses...")
        self.search_input.textChanged.connect(self._apply_filters)

        self.filter_type = QComboBox()
        self.filter_type.setView(QListView(self.filter_type))
        self.filter_type.addItems(["All", "Debit", "Credit"])
        self.filter_type.currentIndexChanged.connect(self._apply_filters)

        self.filter_category = QComboBox()
        self.filter_category.setView(QListView(self.filter_category))
        reload_category_combo(
            self.filter_category, self.ledger_service.get_categories(), include_all=True, preferred="All"
        )
        self.filter_category.currentIndexChanged.connect(self._apply_filters)

        self.lbl_count = QLabel("0 cash transactions")
        self.lbl_count.setProperty("class", "stat-sub")

        self.chk_select_all = QCheckBox("Select All")
        self.chk_select_all.clicked.connect(self._toggle_select_all)

        filter_row.addWidget(_lbl("Search:"))
        filter_row.addWidget(self.search_input, stretch=1)
        filter_row.addWidget(_lbl("Type:"))
        filter_row.addWidget(self.filter_type)
        filter_row.addWidget(_lbl("Category:"))
        filter_row.addWidget(self.filter_category)
        filter_row.addWidget(self.chk_select_all)
        filter_row.addWidget(self.lbl_count)
        main_layout.addLayout(filter_row)

        self.bulk_bar = QFrame()
        self.bulk_bar.setObjectName("bulkActionBar")
        bulk_layout = QHBoxLayout(self.bulk_bar)
        bulk_layout.setContentsMargins(12, 7, 12, 7)
        bulk_layout.setSpacing(10)

        self.lbl_bulk_summary = QLabel("0 selected")
        self.lbl_bulk_summary.setObjectName("bulkSummaryLabel")
        bulk_layout.addWidget(self.lbl_bulk_summary)
        bulk_layout.addStretch()

        self.btn_bulk_update = QPushButton("🏷️ Update Payment / Category")
        self.btn_bulk_update.setProperty("class", "btn-primary")
        self.btn_bulk_update.setCursor(Qt.PointingHandCursor)
        self.btn_bulk_update.clicked.connect(self._on_bulk_update)

        self.btn_bulk_delete = QPushButton("🗑️ Delete Selected")
        self.btn_bulk_delete.setProperty("class", "btn-danger")
        self.btn_bulk_delete.setCursor(Qt.PointingHandCursor)
        self.btn_bulk_delete.clicked.connect(self._on_bulk_delete)

        self.btn_clear_sel = QPushButton("✕ Clear")
        self.btn_clear_sel.setProperty("class", "btn-action")
        self.btn_clear_sel.setCursor(Qt.PointingHandCursor)
        self.btn_clear_sel.clicked.connect(self._clear_selection)

        bulk_layout.addWidget(self.btn_bulk_update)
        bulk_layout.addWidget(self.btn_bulk_delete)
        bulk_layout.addWidget(self.btn_clear_sel)
        self.bulk_bar.hide()
        main_layout.addWidget(self.bulk_bar)

        # 5. Cash Ledger Table
        self.table = QTableWidget()
        self.table.setColumnCount(11)
        self.table.setHorizontalHeaderLabels([
            "☑",
            "S.No",
            "Date",
            "Amount",
            "Credit / Debit",
            "Purpose",
            "Type of Payment",
            "Category",
            "Prev Cash Bal",
            "Net Cash Bal",
            "Actions",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setShowGrid(False)
        self.table.cellDoubleClicked.connect(self._on_table_double_clicked)
        self.table.itemChanged.connect(self._on_item_changed)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 38)
        for col_idx in (1, 2, 3, 4, 6, 7, 8, 9):
            header.setSectionResizeMode(col_idx, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(10, QHeaderView.Fixed)
        self.table.setColumnWidth(10, 165)

        main_layout.addWidget(self.table, stretch=1)

    def refresh(self):
        """Reload cash opening balance, KPI cards, categories, and cash ledger rows."""
        categories = self.ledger_service.get_categories()
        reload_category_combo(self.category_combo, categories, preferred=DEFAULT_CATEGORY)
        reload_category_combo(self.filter_category, categories, include_all=True)

        summary = self.ledger_service.get_cash_summary()
        self.spin_cash_initial.blockSignals(True)
        self.spin_cash_initial.setValue(summary["initial_balance"])
        self.spin_cash_initial.blockSignals(False)

        self.card_opening.update_card(
            title="Cash Opening",
            value=format_currency(summary["initial_balance"]),
            subtitle="Starting cash balance",
            theme="balance",
        )
        self.card_credits.update_card(
            title="Cash Added",
            value=format_currency(summary["total_credits"]),
            subtitle="Cash in / ATM",
            theme="credit",
        )
        self.card_debits.update_card(
            title="Cash Spent",
            value=format_currency(summary["total_debits"]),
            subtitle=f"Top: {summary.get('top_category_name', 'None')}",
            theme="debit",
        )
        self.card_balance.update_card(
            title="Cash in Hand",
            value=format_currency(summary["current_net_balance"]),
            subtitle=f"{summary['total_transactions']} cash entries",
            theme="balance",
        )

        self._apply_filters()

    def _on_save_cash_initial(self):
        new_bal = round(self.spin_cash_initial.value(), 2)
        self.ledger_service.update_cash_initial_balance(new_bal)
        self.refresh()
        self.data_changed.emit()

    def _on_add_category_clicked(self):
        new_cat = prompt_and_add_category(self, self.ledger_service, self.category_combo)
        if new_cat:
            self.categories_changed.emit()

    def _on_add_cash_entry(self):
        amt = self.amount_input.value()
        if amt <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter an amount greater than ₹0.00.")
            self.amount_input.setFocus()
            return

        purpose = self.purpose_input.text().strip()
        if not purpose:
            QMessageBox.warning(self, "Missing Purpose", "Please enter a purpose or description for this cash entry.")
            self.purpose_input.setFocus()
            return

        tx = Transaction(
            transaction_date=self.date_edit.date().toString("yyyy-MM-dd"),
            amount=round(amt, 2),
            transaction_type=self.type_combo.currentText(),
            purpose=purpose,
            payment_type=self.payment_type_combo.currentText(),
            category=self.category_combo.currentText(),
            source=SOURCE_CASH,
        )
        self.ledger_service.add_transaction(tx)
        self.amount_input.setValue(0.0)
        self.purpose_input.clear()
        self.refresh()
        self.data_changed.emit()

    def _apply_filters(self):
        self.all_filtered_records = self.ledger_service.get_filtered_ledger(
            search_purpose=self.search_input.text().strip(),
            tx_type=self.filter_type.currentText(),
            category=self.filter_category.currentText(),
            sort_order="Date (Newest First)",
            source=SOURCE_CASH,
        )
        valid_ids = {t.transaction_id for t in self.all_filtered_records if t.transaction_id is not None}
        self.selected_tx_ids &= valid_ids
        self.lbl_count.setText(f"{len(self.all_filtered_records)} cash entries")
        self._render_table()

    def _render_table(self):
        self._populating_table = True
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(self.all_filtered_records))
            for row_idx, tx in enumerate(self.all_filtered_records):
                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                chk_item.setData(Qt.UserRole, tx.transaction_id)
                chk_item.setCheckState(Qt.Checked if tx.transaction_id in self.selected_tx_ids else Qt.Unchecked)
                self.table.setItem(row_idx, 0, chk_item)

                sno_item = QTableWidgetItem(str(tx.s_no))
                sno_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 1, sno_item)

                date_item = QTableWidgetItem(format_display_date(tx.transaction_date))
                date_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 2, date_item)

                amt_str = ("+ " if tx.is_credit else "- ") + format_currency(tx.amount)
                amt_item = QTableWidgetItem(amt_str)
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                bold_font = QFont()
                bold_font.setBold(True)
                amt_item.setFont(bold_font)
                amt_item.setForeground(QColor("#16A34A" if tx.is_credit else "#DC2626"))
                self.table.setItem(row_idx, 3, amt_item)

                type_item = QTableWidgetItem(tx.transaction_type)
                type_item.setTextAlignment(Qt.AlignCenter)
                type_item.setFont(bold_font)
                type_item.setForeground(QColor("#16A34A" if tx.is_credit else "#DC2626"))
                self.table.setItem(row_idx, 4, type_item)

                self.table.setItem(row_idx, 5, QTableWidgetItem(tx.purpose))

                pay_item = QTableWidgetItem(tx.payment_type)
                pay_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 6, pay_item)

                cat_item = QTableWidgetItem(tx.category)
                cat_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 7, cat_item)

                prev_item = QTableWidgetItem(format_currency(tx.previous_balance or 0.0))
                prev_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row_idx, 8, prev_item)

                net_val = tx.net_balance or 0.0
                net_item = QTableWidgetItem(format_currency(net_val))
                net_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                net_item.setFont(bold_font)
                net_item.setForeground(QColor("#16A34A" if net_val >= 0 else "#DC2626"))
                self.table.setItem(row_idx, 9, net_item)

                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(4, 4, 4, 4)
                action_layout.setSpacing(6)

                btn_edit = QPushButton("✏️ Edit")
                btn_edit.setProperty("class", "btn-tbl-edit")
                btn_edit.setFixedHeight(28)
                btn_edit.setCursor(Qt.PointingHandCursor)
                btn_edit.clicked.connect(lambda checked=False, tid=tx.transaction_id: self._on_edit(tid))

                btn_del = QPushButton("🗑️ Delete")
                btn_del.setProperty("class", "btn-tbl-delete")
                btn_del.setFixedHeight(28)
                btn_del.setCursor(Qt.PointingHandCursor)
                btn_del.clicked.connect(lambda checked=False, t=tx: self._on_delete(t))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_del)
                action_layout.setAlignment(Qt.AlignCenter)
                self.table.setCellWidget(row_idx, 10, action_widget)
        finally:
            self.table.setUpdatesEnabled(True)
            self._populating_table = False

        self._update_bulk_bar()

    def _on_item_changed(self, item: QTableWidgetItem):
        if self._populating_table or item.column() != 0:
            return
        tx_id = item.data(Qt.UserRole)
        if tx_id is None:
            return
        if item.checkState() == Qt.Checked:
            self.selected_tx_ids.add(int(tx_id))
        else:
            self.selected_tx_ids.discard(int(tx_id))
        self._update_bulk_bar()

    def _update_bulk_bar(self):
        all_ids = {t.transaction_id for t in self.all_filtered_records if t.transaction_id is not None}
        self.chk_select_all.blockSignals(True)
        self.chk_select_all.setChecked(bool(all_ids) and all_ids.issubset(self.selected_tx_ids))
        self.chk_select_all.blockSignals(False)

        selected = [t for t in self.all_filtered_records if t.transaction_id in self.selected_tx_ids]
        if selected:
            self.lbl_bulk_summary.setText(format_selection_summary(selected))
            self.bulk_bar.show()
        else:
            self.bulk_bar.hide()

    def _toggle_select_all(self, checked: bool):
        for t in self.all_filtered_records:
            if t.transaction_id is None:
                continue
            if checked:
                self.selected_tx_ids.add(t.transaction_id)
            else:
                self.selected_tx_ids.discard(t.transaction_id)
        self._render_table()

    def _clear_selection(self):
        self.selected_tx_ids.clear()
        self._render_table()

    def _on_bulk_update(self):
        selected_ids = [t.transaction_id for t in self.all_filtered_records if t.transaction_id in self.selected_tx_ids]
        if not selected_ids:
            return
        dlg = BulkUpdateDialog(selected_ids, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_bulk_delete(self):
        selected = [t for t in self.all_filtered_records if t.transaction_id in self.selected_tx_ids]
        if confirm_and_delete_transactions(self, self.ledger_service, selected) > 0:
            self.selected_tx_ids.clear()
            self.refresh()
            self.data_changed.emit()

    def _on_table_double_clicked(self, row: int, col: int):
        if col == 0:
            return
        if 0 <= row < len(self.all_filtered_records):
            tx = self.all_filtered_records[row]
            if tx.transaction_id:
                self._on_edit(tx.transaction_id)

    def _on_edit(self, tx_id: int):
        dlg = EditTransactionDialog(tx_id, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_delete(self, tx: Transaction):
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Permanently delete cash transaction #{tx.s_no}?\n\n"
            f"• Purpose: {tx.purpose}\n"
            f"• Amount: {format_currency(tx.amount)} ({tx.transaction_type})",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes and self.ledger_service.delete_transaction(tx.transaction_id):
            self.refresh()
            self.data_changed.emit()

    def _export_cash_ledger(self):
        filepath, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Cash Ledger",
            f"Cash_Ledger_{QDate.currentDate().toString('yyyyMMdd')}.xlsx",
            "Excel Files (*.xlsx);;CSV Files (*.csv)",
        )
        if not filepath:
            return
        try:
            cash_txs, _ = self.ledger_service.calculate_ledger(source=SOURCE_CASH)
            settings = self.ledger_service.get_settings()
            cash_settings = AppSettings(
                id=settings.id,
                initial_balance=settings.cash_initial_balance,
                cash_initial_balance=settings.cash_initial_balance,
                currency=settings.currency,
                currency_code=settings.currency_code,
                theme=settings.theme,
            )
            summary = self.ledger_service.get_cash_summary()
            if Path(filepath).suffix.lower() == ".csv" or ("CSV" in selected_filter and not filepath.lower().endswith(".xlsx")):
                ExportService.export_to_csv(Path(filepath), cash_txs, settings.cash_initial_balance)
            else:
                ExportService.export_to_excel(Path(filepath), cash_txs, cash_settings, summary)
            QMessageBox.information(self, "Export Successful", f"Cash ledger exported to:\n{filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", f"Could not export cash ledger:\n{str(e)}")
