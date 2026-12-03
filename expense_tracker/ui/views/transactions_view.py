"""
Full transaction history view with search, multi-criteria filtering,
pagination, conditional formatting, and edit/delete actions with confirmation.
"""

import calendar
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Set

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QDoubleValidator, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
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

from expense_tracker.config import PAYMENT_TYPES
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.bank_import_service import BankImportService
from expense_tracker.services.export_service import ExportService
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.bulk_actions import (
    BulkUpdateDialog,
    confirm_and_delete_transactions,
    format_selection_summary,
)
from expense_tracker.ui.components.category_helper import reload_category_combo
from expense_tracker.ui.components.formatters import format_currency, format_display_date


class TransactionsView(QWidget):
    """
    Transactions Ledger Page:
    - Filters: Purpose search, date range, Credit/Debit, Personal/Family, Sort order
    - 9-column Table with conditional formatting:
      S.No, Date, Amount, Credit/Debit, Purpose, Personal/Family, Previous Balance, Net Balance, Actions
    - Pagination controls
    - In-place Edit & Delete with safety confirmation
    - Quick Export buttons (Excel, PDF, CSV)
    """

    edit_transaction_requested = Signal(int)  # Emits tx_id to edit in AddTransactionView
    data_changed = Signal()  # Emitted on deletion to trigger app-wide refresh

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self.current_page = 1
        self.page_size = 25
        self.all_filtered_records: List[Transaction] = []
        self.selected_tx_ids: Set[int] = set()
        self._populating_table = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(8)

        # Header Title and Quick Export Toolbar
        top_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)

        self.title_label = QLabel("Transaction History")
        self.title_label.setProperty("class", "page-title")
        self.subtitle_label = QLabel(
            "Compact chronological ledger with live summary metrics, amount sorting, and running balances."
        )
        self.subtitle_label.setProperty("class", "page-subtitle")

        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        top_layout.addLayout(title_box)
        top_layout.addStretch()

        # Quick Export & Import Buttons
        btn_import = QPushButton("📥 Import Bank File")
        btn_import.setProperty("class", "btn-primary")
        btn_import.clicked.connect(self._import_bank_file)

        btn_excel = QPushButton("📊 Excel")
        btn_excel.setProperty("class", "btn-secondary")
        btn_excel.setToolTip("Export filtered ledger to Excel")
        btn_excel.clicked.connect(self._export_excel)

        btn_pdf = QPushButton("📄 PDF")
        btn_pdf.setProperty("class", "btn-secondary")
        btn_pdf.setToolTip("Export filtered ledger to PDF")
        btn_pdf.clicked.connect(self._export_pdf)

        btn_csv = QPushButton("📁 CSV")
        btn_csv.setProperty("class", "btn-secondary")
        btn_csv.setToolTip("Export filtered ledger to CSV")
        btn_csv.clicked.connect(self._export_csv)

        top_layout.addWidget(btn_import)
        top_layout.addWidget(btn_excel)
        top_layout.addWidget(btn_pdf)
        top_layout.addWidget(btn_csv)
        main_layout.addLayout(top_layout)

        # Compact Filters Bar Card
        filter_card = QFrame()
        filter_card.setProperty("class", "stat-card")
        filter_card.setProperty("compactCard", True)
        filter_card_layout = QVBoxLayout(filter_card)
        filter_card_layout.setContentsMargins(10, 8, 10, 8)
        filter_card_layout.setSpacing(6)

        def _filter_label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setProperty("class", "filter-label")
            return lbl

        # Row 0: Monthly / Yearly / All Time Period Filter + Source Filter
        row_period = QHBoxLayout()
        row_period.setSpacing(6)

        lbl_period = _filter_label("Period:")
        row_period.addWidget(lbl_period)

        self._period_mode_group = QButtonGroup(self)
        self._period_mode_group.setExclusive(True)
        self._mode_buttons = {}
        for label, mode_key in (
            ("🌟 All Time", "all"),
            ("📅 Monthly", "monthly"),
            ("🗓️ Yearly", "yearly"),
            ("🎯 Custom Range", "custom"),
        ):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("class", "btn-secondary")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setChecked(mode_key == "all")
            btn.setProperty("activeFilter", mode_key == "all")
            btn.clicked.connect(lambda checked=False, mk=mode_key: self._select_period_mode(mk))
            self._period_mode_group.addButton(btn)
            self._mode_buttons[mode_key] = btn
            row_period.addWidget(btn)

        self.btn_mode_all = self._mode_buttons["all"]
        self.btn_mode_monthly = self._mode_buttons["monthly"]
        self.btn_mode_yearly = self._mode_buttons["yearly"]
        self.btn_mode_custom = self._mode_buttons["custom"]

        self.combo_period_mode = QComboBox()
        self.combo_period_mode.setView(QListView(self.combo_period_mode))
        self.combo_period_mode.addItem("🌟 All Time", "all")
        self.combo_period_mode.addItem("📅 Monthly", "monthly")
        self.combo_period_mode.addItem("🗓️ Yearly", "yearly")
        self.combo_period_mode.addItem("🎯 Custom Range", "custom")
        self.combo_period_mode.currentIndexChanged.connect(self._on_period_mode_changed)
        self.combo_period_mode.hide()

        self.combo_period_value = QComboBox()
        self.combo_period_value.setView(QListView(self.combo_period_value))
        self.combo_period_value.setMinimumWidth(185)
        self.combo_period_value.currentIndexChanged.connect(self._on_filter_changed)
        self.combo_period_value.hide()
        row_period.addWidget(self.combo_period_value)

        row_period.addSpacing(8)
        lbl_source = _filter_label("Source:")
        self.filter_source = QComboBox()
        self.filter_source.setView(QListView(self.filter_source))
        self.filter_source.setMinimumWidth(165)
        self.filter_source.addItem("📊 All (Account + Cash)", "All")
        self.filter_source.addItem("🏦 Bank Account", "Account")
        self.filter_source.addItem("💵 Cash Wallet", "Cash")
        self.filter_source.currentIndexChanged.connect(self._on_source_changed)
        row_period.addWidget(lbl_source)
        row_period.addWidget(self.filter_source)
        row_period.addStretch()

        filter_card_layout.addLayout(row_period)

        # Row 1: Search + Date Range + Amount Range + Reset
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        # Search by purpose
        lbl_search = _filter_label("Search:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by transaction name, merchant, or keyword...")
        self.search_input.textChanged.connect(self._on_filter_changed)
        row1.addWidget(lbl_search)
        row1.addWidget(self.search_input, stretch=1)

        self.chk_date_filter = QPushButton("📅 Date Range: Off")
        self.chk_date_filter.setCheckable(True)
        self.chk_date_filter.setProperty("class", "btn-secondary")
        self.chk_date_filter.clicked.connect(self._toggle_date_filter)
        row1.addWidget(self.chk_date_filter)

        lbl_from = QLabel("From:")
        lbl_from.setProperty("class", "stat-sub")
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setMinimumWidth(118)
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_from.setEnabled(False)
        self.date_from.dateChanged.connect(self._on_filter_changed)

        lbl_to = QLabel("To:")
        lbl_to.setProperty("class", "stat-sub")
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setMinimumWidth(118)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setEnabled(False)
        self.date_to.dateChanged.connect(self._on_filter_changed)

        row1.addWidget(lbl_from)
        row1.addWidget(self.date_from)
        row1.addWidget(lbl_to)
        row1.addWidget(self.date_to)

        lbl_amt_range = _filter_label("Amount (₹):")
        amt_validator = QDoubleValidator(0.0, 999999999.99, 2, self)
        amt_validator.setNotation(QDoubleValidator.StandardNotation)

        self.min_amount_input = QLineEdit()
        self.min_amount_input.setPlaceholderText("Min ₹")
        self.min_amount_input.setFixedWidth(74)
        self.min_amount_input.setValidator(amt_validator)
        self.min_amount_input.textChanged.connect(self._on_filter_changed)

        lbl_dash = QLabel("–")
        lbl_dash.setProperty("class", "stat-sub")

        self.max_amount_input = QLineEdit()
        self.max_amount_input.setPlaceholderText("Max ₹")
        self.max_amount_input.setFixedWidth(74)
        self.max_amount_input.setValidator(amt_validator)
        self.max_amount_input.textChanged.connect(self._on_filter_changed)

        row1.addWidget(lbl_amt_range)
        row1.addWidget(self.min_amount_input)
        row1.addWidget(lbl_dash)
        row1.addWidget(self.max_amount_input)

        btn_reset = QPushButton("Reset Filters")
        btn_reset.setProperty("class", "btn-action")
        btn_reset.clicked.connect(self._reset_filters)
        row1.addWidget(btn_reset)

        filter_card_layout.addLayout(row1)

        # Row 2: Dropdown Filters + Sort by Amount + Match Count
        row2 = QHBoxLayout()
        row2.setSpacing(8)

        # Credit / Debit Filter
        lbl_type = _filter_label("Type:")
        self.filter_type = QComboBox()
        self.filter_type.addItems(["All", "Credit", "Debit"])
        self.filter_type.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.filter_type.setMinimumContentsLength(6)
        self.filter_type.currentTextChanged.connect(self._on_filter_changed)
        row2.addWidget(lbl_type)
        row2.addWidget(self.filter_type, stretch=1)

        # Type of Payment Filter
        lbl_pay = _filter_label("Payment:")
        self.filter_payment_type = QComboBox()
        self.filter_payment_type.addItems(["All"] + PAYMENT_TYPES)
        self.filter_payment_type.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.filter_payment_type.setMinimumContentsLength(10)
        self.filter_payment_type.currentTextChanged.connect(self._on_filter_changed)
        row2.addWidget(lbl_pay)
        row2.addWidget(self.filter_payment_type, stretch=2)

        # Category Filter
        lbl_cat = _filter_label("Category:")
        self.filter_category = QComboBox()
        reload_category_combo(
            self.filter_category,
            self.ledger_service.get_categories(),
            preferred="All",
            include_all=True,
        )
        self.filter_category.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.filter_category.setMinimumContentsLength(10)
        self.filter_category.currentTextChanged.connect(self._on_filter_changed)
        row2.addWidget(lbl_cat)
        row2.addWidget(self.filter_category, stretch=2)

        lbl_sort = _filter_label("Sort:")
        self.filter_sort = QComboBox()
        self.filter_sort.addItems([
            "Date (Newest First)",
            "Date (Oldest First)",
            "Sort by Amount (High to Low)",
            "Sort by Amount (Low to High)",
        ])
        self.filter_sort.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.filter_sort.setMinimumContentsLength(18)
        self.filter_sort.currentTextChanged.connect(self._on_filter_changed)
        row2.addWidget(lbl_sort)
        row2.addWidget(self.filter_sort, stretch=2)

        # Summary of matching items
        self.lbl_match_count = QLabel("Showing 0 records")
        self.lbl_match_count.setProperty("class", "filter-label")
        row2.addWidget(self.lbl_match_count)

        filter_card_layout.addLayout(row2)
        main_layout.addWidget(filter_card)

        # Compact Live Informative Summary Strip
        self.summary_strip = QFrame()
        self.summary_strip.setObjectName("txSummaryStrip")
        strip_layout = QHBoxLayout(self.summary_strip)
        strip_layout.setContentsMargins(6, 2, 6, 2)
        strip_layout.setSpacing(14)

        self.lbl_summary_count = QLabel("Entries: 0")
        self.lbl_summary_count.setProperty("class", "filter-label")
        self.lbl_summary_credits = QLabel("Credits: +₹0.00")
        self.lbl_summary_credits.setStyleSheet("color: #16A34A; font-weight: 700; font-size: 12px;")
        self.lbl_summary_debits = QLabel("Debits: -₹0.00")
        self.lbl_summary_debits.setStyleSheet("color: #DC2626; font-weight: 700; font-size: 12px;")
        self.lbl_summary_net = QLabel("Net Flow: ₹0.00")
        self.lbl_summary_net.setStyleSheet("font-weight: 700; font-size: 12px;")
        self.lbl_summary_avg = QLabel("Avg / Txn: ₹0.00")
        self.lbl_summary_avg.setProperty("class", "stat-sub")

        strip_layout.addWidget(self.lbl_summary_count)
        strip_layout.addWidget(self.lbl_summary_credits)
        strip_layout.addWidget(self.lbl_summary_debits)
        strip_layout.addWidget(self.lbl_summary_net)
        strip_layout.addStretch()
        strip_layout.addWidget(self.lbl_summary_avg)
        main_layout.addWidget(self.summary_strip)

        # Bulk Selection Action Bar (visible when >= 1 transaction is checked)
        self.bulk_bar = QFrame()
        self.bulk_bar.setObjectName("bulkActionBar")
        bulk_layout = QHBoxLayout(self.bulk_bar)
        bulk_layout.setContentsMargins(10, 5, 10, 5)
        bulk_layout.setSpacing(8)

        self.lbl_bulk_summary = QLabel("0 selected")
        self.lbl_bulk_summary.setObjectName("bulkSummaryLabel")
        bulk_layout.addWidget(self.lbl_bulk_summary)
        bulk_layout.addStretch()

        self.btn_bulk_update = QPushButton("🏷️ Update Payment / Category")
        self.btn_bulk_update.setProperty("class", "btn-primary")
        self.btn_bulk_update.setCursor(Qt.PointingHandCursor)
        self.btn_bulk_update.clicked.connect(self._on_bulk_update)

        self.btn_bulk_export = QPushButton("📤 Export Selected")
        self.btn_bulk_export.setProperty("class", "btn-secondary")
        self.btn_bulk_export.setCursor(Qt.PointingHandCursor)
        self.btn_bulk_export.clicked.connect(self._on_bulk_export)

        self.btn_bulk_delete = QPushButton("🗑️ Delete Selected")
        self.btn_bulk_delete.setProperty("class", "btn-danger")
        self.btn_bulk_delete.setCursor(Qt.PointingHandCursor)
        self.btn_bulk_delete.clicked.connect(self._on_bulk_delete)

        self.btn_clear_selection = QPushButton("✕ Clear")
        self.btn_clear_selection.setProperty("class", "btn-action")
        self.btn_clear_selection.setCursor(Qt.PointingHandCursor)
        self.btn_clear_selection.clicked.connect(self._clear_selection)

        bulk_layout.addWidget(self.btn_bulk_update)
        bulk_layout.addWidget(self.btn_bulk_export)
        bulk_layout.addWidget(self.btn_bulk_delete)
        bulk_layout.addWidget(self.btn_clear_selection)
        self.bulk_bar.hide()
        main_layout.addWidget(self.bulk_bar)

        # Compact 11-Column Table (col 0 = selection checkbox; col 5 = guaranteed visible transaction name)
        self.table = QTableWidget()
        self.table.setObjectName("transactionsTable")
        self.table.setStyleSheet(
            "QToolTip { background-color: #FFFFFF; color: #000000; border: 1px solid #94A3B8; "
            "border-radius: 6px; padding: 6px 8px; font-size: 12px; }"
        )
        self.table.setColumnCount(12)
        self.table.setHorizontalHeaderLabels([
            "☑",
            "#",
            "Date",
            "Amount",
            "Type",
            "Transaction / Purpose",
            "Source",
            "Payment",
            "Category",
            "Prev Bal",
            "Net Bal",
            "Actions",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setShowGrid(False)
        self.table.cellDoubleClicked.connect(self._on_table_double_clicked)
        self.table.itemChanged.connect(self._on_item_changed)

        self._configure_table_columns()
        main_layout.addWidget(self.table, stretch=1)

        # Pagination & Selection Controls Bar
        pag_layout = QHBoxLayout()
        pag_layout.setContentsMargins(0, 2, 0, 0)
        pag_layout.setSpacing(8)

        self.chk_select_page = QCheckBox("Select Page")
        self.chk_select_page.clicked.connect(self._toggle_select_page)
        pag_layout.addWidget(self.chk_select_page)

        self.btn_select_all_matching = QPushButton("Select All Matching")
        self.btn_select_all_matching.setProperty("class", "btn-action")
        self.btn_select_all_matching.setCursor(Qt.PointingHandCursor)
        self.btn_select_all_matching.clicked.connect(self._select_all_matching)
        pag_layout.addWidget(self.btn_select_all_matching)

        # Page size
        lbl_pagesize = QLabel("Per Page:")
        lbl_pagesize.setProperty("class", "stat-sub")
        self.combo_page_size = QComboBox()
        self.combo_page_size.addItems(["10", "25", "50", "100", "All"])
        self.combo_page_size.setCurrentText("25")
        self.combo_page_size.currentTextChanged.connect(self._on_pagesize_changed)
        pag_layout.addWidget(lbl_pagesize)
        pag_layout.addWidget(self.combo_page_size)

        pag_layout.addStretch()

        self.btn_prev_page = QPushButton("◀ Previous")
        self.btn_prev_page.setProperty("class", "btn-secondary")
        self.btn_prev_page.clicked.connect(self._prev_page)

        self.lbl_page_info = QLabel("Page 1 of 1")
        self.lbl_page_info.setStyleSheet("font-weight: 600; color: #475569; padding: 0 8px;")

        self.btn_next_page = QPushButton("Next ▶")
        self.btn_next_page.setProperty("class", "btn-secondary")
        self.btn_next_page.clicked.connect(self._next_page)

        pag_layout.addWidget(self.btn_prev_page)
        pag_layout.addWidget(self.lbl_page_info)
        pag_layout.addWidget(self.btn_next_page)

        main_layout.addLayout(pag_layout)

    def _configure_table_columns(self):
        """Apply compact column widths while keeping Date and Transaction / Purpose fully readable."""
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(30)
        compact_widths = {
            0: 32,   # Checkbox
            1: 40,   # #
            2: 112,  # Complete Date ("29 Sep 2026")
            3: 94,   # Amount
            4: 70,   # Type badge
            6: 94,   # Source of Payment ("🏦 Account" / "💵 Cash")
            7: 88,   # Payment scope
            8: 90,   # Category
            9: 84,   # Prev Bal
            10: 88,  # Net Bal
            11: 138, # Edit & Delete actions with pencil/trash icons
        }
        for col_idx in range(12):
            mode = QHeaderView.Fixed if col_idx in (0, 11) else QHeaderView.Interactive
            header.setSectionResizeMode(col_idx, mode)
            if col_idx in compact_widths:
                self.table.setColumnWidth(col_idx, compact_widths[col_idx])
        self._adjust_purpose_column_width()

    def _adjust_purpose_column_width(self):
        """Ensure Transaction / Purpose (col 5) expands to fill space and never drops below 200px."""
        viewport_w = self.table.viewport().width()
        other_w = sum(self.table.columnWidth(c) for c in range(12) if c != 5)
        target_w = max(200, viewport_w - other_w - 4)
        self.table.setColumnWidth(5, target_w)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "table"):
            self._adjust_purpose_column_width()

    def _sync_period_mode_buttons(self, active_mode: str):
        for mode_key, btn in getattr(self, "_mode_buttons", {}).items():
            is_active = mode_key == active_mode
            btn.blockSignals(True)
            btn.setChecked(is_active)
            btn.setProperty("activeFilter", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.blockSignals(False)

    def _select_period_mode(self, mode_key: str):
        idx = self.combo_period_mode.findData(mode_key)
        if idx >= 0:
            self.combo_period_mode.setCurrentIndex(idx)

    def _sync_period_values(self):
        """Populate monthly or yearly choices for the active source."""
        mode = self.combo_period_mode.currentData() or "all"
        source = self.filter_source.currentData() or "All"
        prev_val = self.combo_period_value.currentData()

        self.combo_period_value.blockSignals(True)
        self.combo_period_value.clear()

        if mode == "monthly":
            months = self.ledger_service.get_available_months(source=source)
            for m in months:
                try:
                    dt = datetime.strptime(m, "%Y-%m")
                    label = dt.strftime("📅 %B %Y")
                except ValueError:
                    label = f"📅 {m}"
                self.combo_period_value.addItem(label, m)
            self.combo_period_value.addItem("📊 All Months", "all_months")
            idx = self.combo_period_value.findData(prev_val)
            self.combo_period_value.setCurrentIndex(idx if idx >= 0 else 0)
            self.combo_period_value.show()
        elif mode == "yearly":
            years = self.ledger_service.get_available_years(source=source)
            self.combo_period_value.addItem("📊 All Years", "all_years")
            for y in years:
                self.combo_period_value.addItem(f"🗓️ Year {y}", y)
            idx = self.combo_period_value.findData(prev_val)
            if idx < 0 and years:
                idx = self.combo_period_value.findData(years[0])
            self.combo_period_value.setCurrentIndex(idx if idx >= 0 else 0)
            self.combo_period_value.show()
        else:
            self.combo_period_value.hide()

        self.combo_period_value.blockSignals(False)

    def _set_custom_range_ui(self, active: bool):
        self.chk_date_filter.blockSignals(True)
        self.chk_date_filter.setChecked(active)
        self.chk_date_filter.setProperty("activeFilter", active)
        self.chk_date_filter.style().unpolish(self.chk_date_filter)
        self.chk_date_filter.style().polish(self.chk_date_filter)
        self.chk_date_filter.setText("📅 Date Range: On" if active else "📅 Date Range: Off")
        self.chk_date_filter.blockSignals(False)
        self.date_from.setEnabled(active)
        self.date_to.setEnabled(active)

    def _on_period_mode_changed(self):
        mode = self.combo_period_mode.currentData() or "all"
        self._sync_period_mode_buttons(mode)
        self._sync_period_values()
        self._set_custom_range_ui(mode == "custom")
        self.current_page = 1
        self.refresh()

    def _on_source_changed(self):
        mode = self.combo_period_mode.currentData() or "all"
        if mode in ("monthly", "yearly"):
            self._sync_period_values()
        self.current_page = 1
        self.refresh()

    def _toggle_date_filter(self):
        active = self.chk_date_filter.isChecked()
        target_mode = "custom" if active else "all"
        self.combo_period_mode.blockSignals(True)
        idx = self.combo_period_mode.findData(target_mode)
        if idx >= 0:
            self.combo_period_mode.setCurrentIndex(idx)
        self.combo_period_mode.blockSignals(False)
        self._sync_period_mode_buttons(target_mode)
        self._sync_period_values()
        self._set_custom_range_ui(active)
        self._on_filter_changed()

    def _resolve_active_date_range(self):
        """Return (start_date, end_date) from active Monthly / Yearly / Custom filter."""
        mode = self.combo_period_mode.currentData() or "all"
        if mode == "monthly":
            val = self.combo_period_value.currentData()
            if val and val != "all_months":
                try:
                    year, month = map(int, str(val).split("-"))
                    last_day = calendar.monthrange(year, month)[1]
                    start_d = f"{year:04d}-{month:02d}-01"
                    end_d = f"{year:04d}-{month:02d}-{last_day:02d}"
                    self.date_from.blockSignals(True)
                    self.date_to.blockSignals(True)
                    self.date_from.setDate(QDate(year, month, 1))
                    self.date_to.setDate(QDate(year, month, last_day))
                    self.date_from.blockSignals(False)
                    self.date_to.blockSignals(False)
                    return start_d, end_d
                except (ValueError, TypeError):
                    pass
            return None, None

        if mode == "yearly":
            val = self.combo_period_value.currentData()
            if val and val != "all_years":
                try:
                    year = int(str(val))
                    start_d = f"{year:04d}-01-01"
                    end_d = f"{year:04d}-12-31"
                    self.date_from.blockSignals(True)
                    self.date_to.blockSignals(True)
                    self.date_from.setDate(QDate(year, 1, 1))
                    self.date_to.setDate(QDate(year, 12, 31))
                    self.date_from.blockSignals(False)
                    self.date_to.blockSignals(False)
                    return start_d, end_d
                except (ValueError, TypeError):
                    pass
            return None, None

        if mode == "custom" or self.chk_date_filter.isChecked():
            return (
                self.date_from.date().toString("yyyy-MM-dd"),
                self.date_to.date().toString("yyyy-MM-dd"),
            )

        return None, None

    def _reset_filters(self):
        self.search_input.clear()
        self.min_amount_input.clear()
        self.max_amount_input.clear()
        self.filter_source.blockSignals(True)
        self.filter_source.setCurrentIndex(self.filter_source.findData("All"))
        self.filter_source.blockSignals(False)
        self.combo_period_mode.blockSignals(True)
        idx = self.combo_period_mode.findData("all")
        if idx >= 0:
            self.combo_period_mode.setCurrentIndex(idx)
        self.combo_period_mode.blockSignals(False)
        self._sync_period_mode_buttons("all")
        self.combo_period_value.hide()
        self.filter_type.setCurrentText("All")
        self.filter_payment_type.setCurrentText("All")
        self.filter_category.setCurrentText("All")
        self.filter_sort.setCurrentText("Date (Newest First)")
        self._set_custom_range_ui(False)
        self.current_page = 1
        self.refresh()

    @staticmethod
    def _parse_amount_bound(field: QLineEdit) -> Optional[float]:
        raw = field.text().strip()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    def _on_filter_changed(self):
        self.current_page = 1
        self.refresh()

    def _on_pagesize_changed(self, text: str):
        if text == "All":
            self.page_size = 999999
        else:
            self.page_size = int(text)
        self.current_page = 1
        self.refresh()

    def _prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self._render_current_page()

    def _next_page(self):
        max_page = max(1, (len(self.all_filtered_records) + self.page_size - 1) // self.page_size)
        if self.current_page < max_page:
            self.current_page += 1
            self._render_current_page()

    def refresh(self):
        """Fetch filtered records and update view."""
        mode = self.combo_period_mode.currentData() or "all"
        if mode in ("monthly", "yearly") and self.combo_period_value.count() == 0:
            self._sync_period_values()

        reload_category_combo(
            self.filter_category,
            self.ledger_service.get_categories(),
            include_all=True,
        )
        search = self.search_input.text().strip()
        f_type = self.filter_type.currentText()
        f_pay = self.filter_payment_type.currentText()
        f_cat = self.filter_category.currentText()
        f_sort = self.filter_sort.currentText()
        source = self.filter_source.currentData() or "All"

        start_d, end_d = self._resolve_active_date_range()
        min_amt = self._parse_amount_bound(self.min_amount_input)
        max_amt = self._parse_amount_bound(self.max_amount_input)

        self.all_filtered_records = self.ledger_service.get_filtered_ledger(
            search_purpose=search,
            start_date=start_d,
            end_date=end_d,
            tx_type=f_type,
            payment_type=f_pay,
            category=f_cat,
            sort_order=f_sort,
            source=source,
            min_amount=min_amt,
            max_amount=max_amt,
        )

        # Keep only selected IDs still present in active filtered records
        valid_ids = {t.transaction_id for t in self.all_filtered_records if t.transaction_id is not None}
        self.selected_tx_ids &= valid_ids

        self._render_current_page()

    def _update_summary_strip(self):
        """Update compact live financial totals for the currently filtered ledger."""
        records = self.all_filtered_records
        count = len(records)
        cred_total = sum(t.amount for t in records if t.is_credit)
        deb_total = sum(t.amount for t in records if t.is_debit)
        net_flow = round(cred_total - deb_total, 2)
        avg_amt = round((cred_total + deb_total) / count, 2) if count > 0 else 0.0

        self.lbl_summary_count.setText(f"Filtered: {count} {'entry' if count == 1 else 'entries'}")
        self.lbl_summary_credits.setText(f"Credits: +{format_currency(cred_total)}")
        self.lbl_summary_debits.setText(f"Debits: -{format_currency(deb_total)}")

        net_prefix = "+" if net_flow > 0 else ("-" if net_flow < 0 else "")
        net_color = "#16A34A" if net_flow >= 0 else "#DC2626"
        self.lbl_summary_net.setText(f"Net Flow: {net_prefix}{format_currency(abs(net_flow))}")
        self.lbl_summary_net.setStyleSheet(f"color: {net_color}; font-weight: 700; font-size: 12px;")
        self.lbl_summary_avg.setText(f"Avg / Txn: {format_currency(avg_amt)}")

    def _build_tx_tooltip(self, tx: Transaction) -> str:
        """Build a concise, informative multi-line tooltip for a transaction row."""
        source_label = "💵 Cash Wallet" if tx.is_cash else "🏦 Bank Account"
        lines = [
            f"Transaction: {tx.purpose}",
            f"Amount: {'+' if tx.is_credit else '-'}{format_currency(tx.amount)} ({tx.transaction_type})",
            f"Date: {format_display_date(tx.transaction_date)} ({tx.transaction_date})",
        ]
        if tx.value_date and tx.value_date != tx.transaction_date:
            lines.append(f"Value Date: {tx.value_date}")
        if tx.reference_number:
            lines.append(f"Ref #: {tx.reference_number}")
        lines.extend([
            f"Source: {source_label}  •  Payment: {tx.payment_type}  •  Category: {tx.category}",
            f"Balance: {format_currency(tx.previous_balance or 0.0)} → {format_currency(tx.net_balance or 0.0)}",
        ])
        return "\n".join(lines)

    def _render_current_page(self):
        total_records = len(self.all_filtered_records)
        total_pages = max(1, (total_records + self.page_size - 1) // self.page_size)

        if self.current_page > total_pages:
            self.current_page = total_pages

        start_idx = (self.current_page - 1) * self.page_size
        end_idx = min(start_idx + self.page_size, total_records)
        page_records = self.all_filtered_records[start_idx:end_idx]

        self.lbl_match_count.setText(f"Showing {total_records} matching")
        self._update_summary_strip()
        self.lbl_page_info.setText(f"Page {self.current_page} of {total_pages}")
        self.btn_prev_page.setEnabled(self.current_page > 1)
        self.btn_next_page.setEnabled(self.current_page < total_pages)

        is_dark = self.ledger_service.get_settings().theme == "dark"
        credit_tint = QColor("#0F2E22" if is_dark else "#ECFDF5")
        debit_tint = QColor("#3B1218" if is_dark else "#FEF2F2")
        muted_color = QColor("#94A3B8" if is_dark else "#64748B")
        purpose_color = QColor("#F1F5F9" if is_dark else "#0F172A")
        payment_colors = {
            "Personal": QColor("#60A5FA" if is_dark else "#2563EB"),
            "Family": QColor("#FBBF24" if is_dark else "#B45309"),
            "Grandparent's Family": QColor("#34D399" if is_dark else "#047857"),
        }

        bold_font = QFont()
        bold_font.setBold(True)
        semi_font = QFont()
        semi_font.setWeight(QFont.DemiBold)

        self._populating_table = True
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(page_records))

            for row_idx, tx in enumerate(page_records):
                row_tooltip = self._build_tx_tooltip(tx)
                row_tint = credit_tint if tx.is_credit else debit_tint

                # 0. Selection Checkbox
                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                chk_item.setData(Qt.UserRole, tx.transaction_id)
                chk_item.setCheckState(Qt.Checked if tx.transaction_id in self.selected_tx_ids else Qt.Unchecked)
                self.table.setItem(row_idx, 0, chk_item)

                # 1. S.No
                sno_item = QTableWidgetItem(str(tx.s_no))
                sno_item.setTextAlignment(Qt.AlignCenter)
                sno_item.setForeground(muted_color)
                sno_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 1, sno_item)

                # 2. Date
                date_item = QTableWidgetItem(format_display_date(tx.transaction_date))
                date_item.setTextAlignment(Qt.AlignCenter)
                date_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 2, date_item)

                # 3. Amount (Bold conditional color + soft tint)
                amt_str = ("+" if tx.is_credit else "-") + format_currency(tx.amount)
                amt_item = QTableWidgetItem(amt_str)
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                amt_item.setFont(bold_font)
                amt_item.setBackground(row_tint)
                amt_item.setForeground(QColor("#22C55E" if is_dark else "#16A34A") if tx.is_credit else QColor("#F87171" if is_dark else "#DC2626"))
                amt_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 3, amt_item)

                # 4. Type badge ("↑ Credit" / "↓ Debit")
                type_label = "↑ Credit" if tx.is_credit else "↓ Debit"
                type_item = QTableWidgetItem(type_label)
                type_item.setTextAlignment(Qt.AlignCenter)
                type_item.setFont(bold_font)
                type_item.setBackground(row_tint)
                type_item.setForeground(QColor("#22C55E" if is_dark else "#16A34A") if tx.is_credit else QColor("#F87171" if is_dark else "#DC2626"))
                type_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 4, type_item)

                # 5. Transaction / Purpose (bold primary text + complete hover tooltip)
                purpose_item = QTableWidgetItem(tx.purpose)
                purpose_item.setFont(semi_font)
                purpose_item.setForeground(purpose_color)
                purpose_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 5, purpose_item)

                # 6. Source of Payment ("🏦 Account" / "💵 Cash")
                src_text = "💵 Cash" if tx.is_cash else "🏦 Account"
                src_item = QTableWidgetItem(src_text)
                src_item.setTextAlignment(Qt.AlignCenter)
                src_item.setFont(semi_font)
                src_color = QColor("#FBBF24" if is_dark else "#D97706") if tx.is_cash else QColor("#60A5FA" if is_dark else "#2563EB")
                src_item.setForeground(src_color)
                src_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 6, src_item)

                # 7. Payment Scope
                pay_item = QTableWidgetItem(tx.payment_type)
                pay_item.setTextAlignment(Qt.AlignCenter)
                pay_item.setFont(semi_font)
                if tx.payment_type in payment_colors:
                    pay_item.setForeground(payment_colors[tx.payment_type])
                pay_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 7, pay_item)

                # 8. Category
                cat_item = QTableWidgetItem(tx.category)
                cat_item.setTextAlignment(Qt.AlignCenter)
                cat_item.setForeground(muted_color)
                cat_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 8, cat_item)

                # 9. Previous Balance
                prev_bal = tx.previous_balance or 0.0
                prev_item = QTableWidgetItem(format_currency(prev_bal))
                prev_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                prev_item.setForeground(muted_color)
                prev_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 9, prev_item)

                # 10. Net Balance
                net_bal = tx.net_balance or 0.0
                net_item = QTableWidgetItem(format_currency(net_bal))
                net_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                net_item.setFont(bold_font)
                net_item.setForeground(QColor("#22C55E" if is_dark else "#16A34A") if net_bal >= 0 else QColor("#F87171" if is_dark else "#DC2626"))
                net_item.setToolTip(row_tooltip)
                self.table.setItem(row_idx, 10, net_item)

                # 11. Actions (Previous pencil & trash icon buttons)
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(2, 2, 2, 2)
                action_layout.setSpacing(5)

                btn_edit = QPushButton("✏️ Edit")
                btn_edit.setProperty("class", "btn-tbl-edit")
                btn_edit.setFixedHeight(26)
                btn_edit.setCursor(Qt.PointingHandCursor)
                btn_edit.setToolTip(f"Edit transaction #{tx.transaction_id}")
                btn_edit.clicked.connect(lambda checked=False, tid=tx.transaction_id: self._on_edit(tid))

                btn_del = QPushButton("🗑️ Delete")
                btn_del.setProperty("class", "btn-tbl-delete")
                btn_del.setFixedHeight(26)
                btn_del.setCursor(Qt.PointingHandCursor)
                btn_del.setToolTip(f"Delete transaction #{tx.transaction_id}")
                btn_del.clicked.connect(lambda checked=False, t=tx: self._on_delete(t))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_del)
                action_layout.setAlignment(Qt.AlignCenter)

                self.table.setCellWidget(row_idx, 11, action_widget)
        finally:
            self.table.setUpdatesEnabled(True)
            self._populating_table = False

        self._adjust_purpose_column_width()
        self._update_bulk_bar(page_records)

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

    def _get_page_records(self) -> List[Transaction]:
        start_idx = (self.current_page - 1) * self.page_size
        end_idx = min(start_idx + self.page_size, len(self.all_filtered_records))
        return self.all_filtered_records[start_idx:end_idx]

    def _get_selected_transactions(self) -> List[Transaction]:
        return [t for t in self.all_filtered_records if t.transaction_id in self.selected_tx_ids]

    def _update_bulk_bar(self, page_records: Optional[List[Transaction]] = None):
        if page_records is None:
            page_records = self._get_page_records()

        page_ids = {t.transaction_id for t in page_records if t.transaction_id is not None}
        all_page_checked = bool(page_ids) and page_ids.issubset(self.selected_tx_ids)
        self.chk_select_page.blockSignals(True)
        self.chk_select_page.setChecked(all_page_checked)
        self.chk_select_page.setEnabled(bool(page_ids))
        self.chk_select_page.blockSignals(False)
        self.btn_select_all_matching.setEnabled(bool(self.all_filtered_records))

        selected_txs = self._get_selected_transactions()
        if selected_txs:
            self.lbl_bulk_summary.setText(format_selection_summary(selected_txs))
            self.bulk_bar.show()
        else:
            self.bulk_bar.hide()

    def _toggle_select_page(self, checked: bool):
        page_records = self._get_page_records()
        for t in page_records:
            if t.transaction_id is None:
                continue
            if checked:
                self.selected_tx_ids.add(t.transaction_id)
            else:
                self.selected_tx_ids.discard(t.transaction_id)
        self._render_current_page()

    def _select_all_matching(self):
        for t in self.all_filtered_records:
            if t.transaction_id is not None:
                self.selected_tx_ids.add(t.transaction_id)
        self._render_current_page()

    def _clear_selection(self):
        self.selected_tx_ids.clear()
        self._render_current_page()

    def _on_bulk_update(self):
        selected_ids = [t.transaction_id for t in self._get_selected_transactions() if t.transaction_id is not None]
        if not selected_ids:
            return
        dlg = BulkUpdateDialog(selected_ids, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_bulk_delete(self):
        selected_txs = self._get_selected_transactions()
        if confirm_and_delete_transactions(self, self.ledger_service, selected_txs) > 0:
            self.selected_tx_ids.clear()
            self.refresh()
            self.data_changed.emit()

    def _on_bulk_export(self):
        selected_txs = self._get_selected_transactions()
        if not selected_txs:
            return
        filepath, selected_filter = QFileDialog.getSaveFileName(
            self,
            f"Export {len(selected_txs)} Selected Transactions",
            f"Selected_Transactions_{QDate.currentDate().toString('yyyyMMdd')}.xlsx",
            "Excel Files (*.xlsx);;PDF Files (*.pdf);;CSV Files (*.csv)",
        )
        if not filepath:
            return
        try:
            settings = self.ledger_service.get_settings()
            summary = self.ledger_service.get_dashboard_summary()
            ext = Path(filepath).suffix.lower()
            if ext == ".pdf" or "PDF" in selected_filter and ext != ".xlsx" and ext != ".csv":
                ExportService.export_to_pdf(filepath, selected_txs, settings, summary)
            elif ext == ".csv" or "CSV" in selected_filter and ext != ".xlsx":
                ExportService.export_to_csv(filepath, selected_txs, settings.initial_balance)
            else:
                ExportService.export_to_excel(filepath, selected_txs, settings, summary)
            QMessageBox.information(
                self,
                "Export Successful",
                f"Exported {len(selected_txs)} selected transaction(s) to:\n{filepath}",
            )
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", f"Could not export selected transactions:\n{str(e)}")

    def _on_edit(self, tx_id: int):
        from expense_tracker.ui.components.edit_dialog import EditTransactionDialog
        dlg = EditTransactionDialog(tx_id, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_table_double_clicked(self, row: int, col: int):
        if col == 0:
            return
        start_idx = (self.current_page - 1) * self.page_size
        idx = start_idx + row
        if 0 <= idx < len(self.all_filtered_records):
            tx = self.all_filtered_records[idx]
            if tx and tx.transaction_id:
                self._on_edit(tx.transaction_id)

    def _on_delete(self, tx: Transaction):
        """Confirm before deleting, then delete and trigger recalculation."""
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to permanently delete this transaction?\n\n"
            f"• S.No: #{tx.s_no}\n"
            f"• Date: {tx.transaction_date}\n"
            f"• Purpose: {tx.purpose}\n"
            f"• Amount: {format_currency(tx.amount)} ({tx.transaction_type})\n\n"
            f"⚠️ All downstream balances will be recalculated automatically.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            success = self.ledger_service.delete_transaction(tx.transaction_id)
            if success:
                QMessageBox.information(
                    self,
                    "Deleted",
                    f"Transaction #{tx.s_no} deleted successfully.\nBalances have been dynamically updated.",
                )
                self.refresh()
                self.data_changed.emit()
            else:
                QMessageBox.warning(self, "Error", "Failed to delete transaction.")

    def _export_excel(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Export Ledger to Excel",
            f"Expense_Ledger_{QDate.currentDate().toString('yyyyMMdd')}.xlsx",
            "Excel Files (*.xlsx)",
        )
        if filepath:
            try:
                txs, _ = self.ledger_service.calculate_ledger()
                settings = self.ledger_service.get_settings()
                summary = self.ledger_service.get_dashboard_summary()
                ExportService.export_to_excel(filepath, txs, settings, summary)
                QMessageBox.information(
                    self,
                    "Export Successful",
                    f"Excel workbook generated successfully with reconciled running balances:\n{filepath}",
                )
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export to Excel:\n{str(e)}")

    def _export_pdf(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Export Ledger to PDF",
            f"Expense_Report_{QDate.currentDate().toString('yyyyMMdd')}.pdf",
            "PDF Files (*.pdf)",
        )
        if filepath:
            try:
                txs, _ = self.ledger_service.calculate_ledger()
                settings = self.ledger_service.get_settings()
                summary = self.ledger_service.get_dashboard_summary()
                ExportService.export_to_pdf(filepath, txs, settings, summary)
                QMessageBox.information(
                    self,
                    "Export Successful",
                    f"Professional PDF report generated successfully:\n{filepath}",
                )
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export to PDF:\n{str(e)}")

    def _export_csv(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Export Ledger to CSV",
            f"Expense_Ledger_{QDate.currentDate().toString('yyyyMMdd')}.csv",
            "CSV Files (*.csv)",
        )
        if filepath:
            try:
                txs, _ = self.ledger_service.calculate_ledger()
                settings = self.ledger_service.get_settings()
                ExportService.export_to_csv(filepath, txs, settings.initial_balance)
                QMessageBox.information(
                    self,
                    "Export Successful",
                    f"CSV file exported successfully:\n{filepath}",
                )
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export to CSV:\n{str(e)}")

    def _import_bank_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select Bank Statement or Transactions File",
            "",
            "Supported Files (*.xlsx *.xls *.csv *.tsv);;Excel Files (*.xlsx *.xls);;CSV Files (*.csv);;All Files (*.*)",
        )
        if not filepath:
            return

        try:
            importer = BankImportService(self.ledger_service.db)
            parsed_txs = importer.parse_file(Path(filepath))

            if not parsed_txs:
                QMessageBox.warning(
                    self,
                    "No Transactions Found",
                    "No valid transactions could be parsed from the selected document.\n"
                    "Ensure the document contains Date, Amount/Debit/Credit, and Description columns.",
                )
                return

            total_cred = sum(t.amount for t in parsed_txs if t.is_credit)
            total_deb = sum(t.amount for t in parsed_txs if t.is_debit)
            init_bal_note = ""
            if parsed_txs[0].previous_balance is not None:
                init_bal_note = (
                    f"• Initial Balance (from 1st transaction): "
                    f"{format_currency(parsed_txs[0].previous_balance)}\n"
                )

            reply = QMessageBox.question(
                self,
                "Confirm Import",
                f"Successfully parsed {len(parsed_txs)} transactions from file:\n\n"
                f"• Credits (Income): {format_currency(total_cred)}\n"
                f"• Debits (Expenses): {format_currency(total_deb)}\n"
                f"{init_bal_note}"
                f"• Date Range: {parsed_txs[0].transaction_date} to {parsed_txs[-1].transaction_date}\n\n"
                f"Would you like to import these transactions into your ledger?\n"
                f"(Duplicate entries matching existing records will be skipped automatically).",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )

            if reply == QMessageBox.Yes:
                imported, skipped = importer.import_transactions(
                    parsed_txs, skip_duplicates=True, update_initial_balance=True
                )
                QMessageBox.information(
                    self,
                    "Import Complete",
                    f"Successfully imported {imported} transactions into the database.\n"
                    f"({skipped} duplicate entries were skipped).\n\n"
                    f"All chronological running balances have been updated automatically.",
                )
                self.refresh()
                self.data_changed.emit()
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"Failed to parse or import bank file:\n{str(e)}")

