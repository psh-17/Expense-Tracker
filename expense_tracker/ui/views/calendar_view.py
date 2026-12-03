"""
Interactive month-wise financial calendar view.
Displays daily income/expense badges, monthly summary KPIs,
and an interactive day ledger details panel.
"""

import calendar
from collections import defaultdict
from datetime import date, datetime
from typing import Dict, List, Optional, Set

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListView,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.bulk_actions import (
    BulkUpdateDialog,
    confirm_and_delete_transactions,
    format_selection_summary,
)
from expense_tracker.ui.components.edit_dialog import EditTransactionDialog
from expense_tracker.ui.components.formatters import format_currency, format_display_date


class DayCellWidget(QFrame):
    """
    A single calendar day cell widget displaying day number,
    daily credit badge, daily debit badge, and transaction count.
    """

    clicked = Signal(str)  # Emits date string YYYY-MM-DD

    def __init__(self, day_date: date, is_current_month: bool, is_today: bool, is_dark: bool = False, parent=None):
        super().__init__(parent)
        self.day_date = day_date
        self.date_str = day_date.strftime("%Y-%m-%d")
        self.is_current_month = is_current_month
        self.is_today = is_today
        self.is_dark = is_dark
        self.is_selected = False

        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(70, 75)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)

        # Top row: Day Number + Today tag
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_day = QLabel(str(self.day_date.day))
        if self.is_dark:
            day_color = "#F1F5F9" if self.is_current_month else "#64748B"
        else:
            day_color = "#1E293B" if self.is_current_month else "#94A3B8"
        self.lbl_day.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {day_color};"
            if self.is_current_month
            else f"font-size: 12px; color: {day_color};"
        )
        top_row.addWidget(self.lbl_day)
        top_row.addStretch()

        if self.is_today:
            lbl_today_badge = QLabel("TODAY")
            lbl_today_badge.setStyleSheet(
                "background-color: #2563EB; color: white; font-size: 8px; font-weight: 800; "
                "border-radius: 3px; padding: 1px 4px;"
            )
            top_row.addWidget(lbl_today_badge)

        layout.addLayout(top_row)

        # Badges for Credits & Debits
        self.lbl_credit = QLabel()
        if self.is_dark:
            self.lbl_credit.setStyleSheet(
                "color: #4ADE80; font-size: 10px; font-weight: 700; background-color: #052E16; "
                "border-radius: 4px; padding: 1px 3px;"
            )
        else:
            self.lbl_credit.setStyleSheet(
                "color: #16A34A; font-size: 10px; font-weight: 700; background-color: #DCFCE7; "
                "border-radius: 4px; padding: 1px 3px;"
            )
        self.lbl_credit.hide()

        self.lbl_debit = QLabel()
        if self.is_dark:
            self.lbl_debit.setStyleSheet(
                "color: #FCA5A5; font-size: 10px; font-weight: 700; background-color: #450A0A; "
                "border-radius: 4px; padding: 1px 3px;"
            )
        else:
            self.lbl_debit.setStyleSheet(
                "color: #DC2626; font-size: 10px; font-weight: 700; background-color: #FEE2E2; "
                "border-radius: 4px; padding: 1px 3px;"
            )
        self.lbl_debit.hide()

        self.lbl_count = QLabel()
        self.lbl_count.setStyleSheet(
            f"color: {'#94A3B8' if self.is_dark else '#64748B'}; font-size: 9px; font-weight: 600;"
        )
        self.lbl_count.hide()

        layout.addWidget(self.lbl_credit)
        layout.addWidget(self.lbl_debit)
        layout.addStretch()
        layout.addWidget(self.lbl_count)

        self._update_style()

    def set_day_data(self, total_credit: float, total_debit: float, count: int):
        if total_credit > 0:
            self.lbl_credit.setText(f"+₹{total_credit:,.0f}")
            self.lbl_credit.show()
        else:
            self.lbl_credit.hide()

        if total_debit > 0:
            self.lbl_debit.setText(f"-₹{total_debit:,.0f}")
            self.lbl_debit.show()
        else:
            self.lbl_debit.hide()

        if count > 0:
            self.lbl_count.setText(f"{count} txn{'s' if count > 1 else ''}")
            self.lbl_count.show()
        else:
            self.lbl_count.hide()

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self._update_style()

    def _update_style(self):
        if self.is_dark:
            bg = "#1E293B" if self.is_current_month else "#0F172A"
            border_color = "#334155"
        else:
            bg = "#FFFFFF" if self.is_current_month else "#F8FAFC"
            border_color = "#E2E8F0"
        border_width = "1px"

        if self.is_today:
            border_color = "#3B82F6"
            border_width = "2px"

        if self.is_selected:
            bg = "#1E3A8A" if self.is_dark else "#EFF6FF"
            border_color = "#60A5FA" if self.is_dark else "#2563EB"
            border_width = "2px"

        self.setStyleSheet(f"""
            DayCellWidget {{
                background-color: {bg};
                border: {border_width} solid {border_color};
                border-radius: 8px;
            }}
            DayCellWidget:hover {{
                border: 2px solid #60A5FA;
            }}
        """)

    def mousePressEvent(self, event):
        self.clicked.emit(self.date_str)
        super().mousePressEvent(event)


class CalendarView(QWidget):
    """
    Monthly Calendar Ledger View with day-by-day badges,
    month summaries, and interactive day transaction inspector.
    """

    navigate_to = Signal(str)
    add_transaction_for_date = Signal(str)  # Emits date YYYY-MM-DD
    edit_transaction_requested = Signal(int)
    data_changed = Signal()  # Emitted on update/delete to refresh all app views

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self.current_year = date.today().year
        self.current_month = date.today().month
        self.selected_date_str = date.today().strftime("%Y-%m-%d")
        self.day_cells: Dict[str, DayCellWidget] = {}
        self.selected_day_tx_ids: Set[int] = set()
        self._current_day_txs: List[Transaction] = []
        self._populating_day_table = False

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 20, 28, 20)
        main_layout.setSpacing(14)

        # 1. Header Toolbar
        top_bar = QHBoxLayout()

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("Monthly Financial Calendar")
        title_lbl.setProperty("class", "page-title")
        subtitle_lbl = QLabel("Month-wise breakdown of daily transactions, income, and expenditures.")
        subtitle_lbl.setProperty("class", "page-subtitle")
        title_box.addWidget(title_lbl)
        title_box.addWidget(subtitle_lbl)
        top_bar.addLayout(title_box)

        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        # Month Navigation Controls Card
        self.navigation_card = QFrame()
        self.navigation_card.setObjectName("navigationCard")

        self.navigation_layout = QHBoxLayout(self.navigation_card)
        self.navigation_layout.setContentsMargins(12, 8, 12, 8)
        self.navigation_layout.setSpacing(10)

        # Previous Month
        self.btn_prev_month = QPushButton("◀ Prev")
        self.btn_prev_month.setProperty("class", "btn-secondary")
        self.btn_prev_month.setCursor(Qt.PointingHandCursor)
        self.btn_prev_month.clicked.connect(self._prev_month)

        # Month ComboBox
        self.combo_calendar_month = QComboBox()
        self.combo_calendar_month.setObjectName("periodCombo")
        self.combo_calendar_month.setView(QListView(self.combo_calendar_month))
        self.combo_calendar_month.setMinimumWidth(220)
        self.combo_calendar_month.setFixedHeight(40)
        self.combo_calendar_month.setCursor(Qt.PointingHandCursor)
        self.combo_calendar_month.currentIndexChanged.connect(
            self._on_combo_month_changed
        )

        # Next Month
        self.btn_next_month = QPushButton("Next ▶")
        self.btn_next_month.setProperty("class", "btn-secondary")
        self.btn_next_month.setCursor(Qt.PointingHandCursor)
        self.btn_next_month.clicked.connect(self._next_month)

        # Today
        self.btn_today = QPushButton("Today")
        self.btn_today.setProperty("class", "btn-action")
        self.btn_today.setCursor(Qt.PointingHandCursor)
        self.btn_today.clicked.connect(self._jump_to_today)

        # Source filter: View All (Account + Cash), Account only, or Cash only
        lbl_src = QLabel("Source:")
        lbl_src.setProperty("class", "filter-label")
        self.combo_source = QComboBox()
        self.combo_source.setView(QListView(self.combo_source))
        self.combo_source.setMinimumWidth(185)
        self.combo_source.setFixedHeight(40)
        self.combo_source.setCursor(Qt.PointingHandCursor)
        self.combo_source.addItem("📊 All (Account + Cash)", "All")
        self.combo_source.addItem("🏦 Bank Account", "Account")
        self.combo_source.addItem("💵 Cash Wallet", "Cash")
        self.combo_source.currentIndexChanged.connect(lambda: self.refresh())

        self.navigation_layout.addWidget(self.btn_prev_month)
        self.navigation_layout.addWidget(self.combo_calendar_month, 1)
        self.navigation_layout.addWidget(self.btn_next_month)
        self.navigation_layout.addWidget(self.btn_today)
        self.navigation_layout.addWidget(lbl_src)
        self.navigation_layout.addWidget(self.combo_source)

        main_layout.addWidget(self.navigation_card)

        # 2. Month KPI Summary Row (4 Cards)
        summary_row = QHBoxLayout()
        summary_row.setSpacing(12)

        self.card_month_income = self._create_mini_stat("MONTH INCOME", "₹0.00", "#16A34A")
        self.card_month_expense = self._create_mini_stat("MONTH EXPENSES", "₹0.00", "#DC2626")
        self.card_month_net = self._create_mini_stat("NET BALANCE CHANGE", "₹0.00", "#2563EB")
        self.card_month_count = self._create_mini_stat("TRANSACTIONS", "0 Entries", "#475569")

        summary_row.addWidget(self.card_month_income)
        summary_row.addWidget(self.card_month_expense)
        summary_row.addWidget(self.card_month_net)
        summary_row.addWidget(self.card_month_count)

        main_layout.addLayout(summary_row)

        # 3. Main Splitter: Calendar Grid on Left, Day Ledger Details on Right
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Left Widget: Calendar Card
        cal_card = QFrame()
        cal_card.setProperty("class", "stat-card")
        cal_card_layout = QVBoxLayout(cal_card)
        cal_card_layout.setContentsMargins(12, 12, 12, 12)
        cal_card_layout.setSpacing(6)

        # Day of week headers
        dow_layout = QGridLayout()
        dow_layout.setSpacing(6)
        days_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for col_idx, d_name in enumerate(days_names):
            lbl_dow = QLabel(d_name.upper())
            lbl_dow.setAlignment(Qt.AlignCenter)
            lbl_dow.setStyleSheet(
                "font-size: 11px; font-weight: 700; color: #DC2626; padding: 4px;"
                if col_idx == 0 or col_idx == 6
                else "font-size: 11px; font-weight: 700; color: #475569; padding: 4px;"
            )
            dow_layout.addWidget(lbl_dow, 0, col_idx)

        cal_card_layout.addLayout(dow_layout)

        # Dynamic Grid for Day Cells (6 rows x 7 columns)
        self.grid_days = QGridLayout()
        self.grid_days.setSpacing(6)
        cal_card_layout.addLayout(self.grid_days)

        splitter.addWidget(cal_card)

        # Right Widget: Day Transaction Inspector Pane
        inspector_card = QFrame()
        inspector_card.setProperty("class", "stat-card")
        inspector_card.setMinimumWidth(320)
        self.inspector_layout = QVBoxLayout(inspector_card)
        self.inspector_layout.setContentsMargins(14, 14, 14, 14)
        self.inspector_layout.setSpacing(10)

        # Day header
        day_top_row = QHBoxLayout()
        self.lbl_selected_date = QLabel("Selected Day")
        self.lbl_selected_date.setProperty("class", "section-title")
        day_top_row.addWidget(self.lbl_selected_date)
        day_top_row.addStretch()

        self.btn_add_on_day = QPushButton("➕ Add on Date")
        self.btn_add_on_day.setProperty("class", "btn-primary")
        self.btn_add_on_day.clicked.connect(self._on_add_on_day_clicked)
        day_top_row.addWidget(self.btn_add_on_day)

        self.inspector_layout.addLayout(day_top_row)

        # Selected day summary totals + select-all toggle
        day_sub_row = QHBoxLayout()
        self.lbl_day_summary = QLabel("Day Totals: ₹0.00")
        self.lbl_day_summary.setStyleSheet("font-size: 11px; color: #64748B; font-weight: 600;")
        day_sub_row.addWidget(self.lbl_day_summary, stretch=1)
        self.chk_day_select_all = QCheckBox("Select All")
        self.chk_day_select_all.clicked.connect(self._toggle_day_select_all)
        self.chk_day_select_all.hide()
        day_sub_row.addWidget(self.chk_day_select_all)
        self.inspector_layout.addLayout(day_sub_row)

        # Compact Bulk Action Bar for Day Inspector
        self.day_bulk_bar = QFrame()
        self.day_bulk_bar.setObjectName("bulkActionBar")
        day_bulk_layout = QHBoxLayout(self.day_bulk_bar)
        day_bulk_layout.setContentsMargins(8, 5, 8, 5)
        day_bulk_layout.setSpacing(6)

        self.lbl_day_bulk_summary = QLabel("0 selected")
        self.lbl_day_bulk_summary.setObjectName("bulkSummaryLabel")
        day_bulk_layout.addWidget(self.lbl_day_bulk_summary, stretch=1)

        self.btn_day_bulk_update = QPushButton("🏷️ Update")
        self.btn_day_bulk_update.setProperty("class", "btn-primary")
        self.btn_day_bulk_update.setCursor(Qt.PointingHandCursor)
        self.btn_day_bulk_update.clicked.connect(self._on_day_bulk_update)

        self.btn_day_bulk_delete = QPushButton("🗑️ Delete")
        self.btn_day_bulk_delete.setProperty("class", "btn-danger")
        self.btn_day_bulk_delete.setCursor(Qt.PointingHandCursor)
        self.btn_day_bulk_delete.clicked.connect(self._on_day_bulk_delete)

        self.btn_day_clear_sel = QPushButton("✕")
        self.btn_day_clear_sel.setProperty("class", "btn-action")
        self.btn_day_clear_sel.setCursor(Qt.PointingHandCursor)
        self.btn_day_clear_sel.clicked.connect(self._clear_day_selection)

        day_bulk_layout.addWidget(self.btn_day_bulk_update)
        day_bulk_layout.addWidget(self.btn_day_bulk_delete)
        day_bulk_layout.addWidget(self.btn_day_clear_sel)
        self.day_bulk_bar.hide()
        self.inspector_layout.addWidget(self.day_bulk_bar)

        # Table of transactions on selected day (col 0 = selection checkbox)
        self.day_table = QTableWidget()
        self.day_table.setColumnCount(9)
        self.day_table.setHorizontalHeaderLabels([
            "☑", "Source", "Type", "Amount", "Purpose", "Payment Type", "Category", "Net Bal", "Actions"
        ])
        self.day_table.setAlternatingRowColors(True)
        self.day_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.day_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.day_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.day_table.verticalHeader().setVisible(False)
        self.day_table.verticalHeader().setDefaultSectionSize(42)
        self.day_table.setShowGrid(False)
        self.day_table.cellDoubleClicked.connect(self._on_table_double_clicked)
        self.day_table.itemChanged.connect(self._on_day_item_changed)

        d_header = self.day_table.horizontalHeader()
        d_header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.day_table.setColumnWidth(0, 34)
        d_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(4, QHeaderView.Stretch)
        d_header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        d_header.setSectionResizeMode(8, QHeaderView.Fixed)
        self.day_table.setColumnWidth(8, 145)

        self.inspector_layout.addWidget(self.day_table, stretch=1)

        # Empty state label for day
        self.lbl_day_empty = QLabel("No transactions recorded on this date.\nClick 'Add on Date' to log an entry.")
        self.lbl_day_empty.setAlignment(Qt.AlignCenter)
        self.lbl_day_empty.setStyleSheet("color: #94A3B8; font-style: italic; padding: 30px;")
        self.lbl_day_empty.hide()
        self.inspector_layout.addWidget(self.lbl_day_empty)

        splitter.addWidget(inspector_card)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        main_layout.addWidget(splitter, stretch=1)

    def _create_mini_stat(self, title: str, initial_val: str, color_hex: str) -> QFrame:
        frame = QFrame()
        frame.setProperty("class", "stat-card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)

        lbl_t = QLabel(title)
        lbl_t.setProperty("class", "stat-title")
        lbl_v = QLabel(initial_val)
        lbl_v.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {color_hex};")
        lbl_v.setObjectName("valLabel")

        layout.addWidget(lbl_t)
        layout.addWidget(lbl_v)
        return frame

    def _set_mini_stat(self, frame: QFrame, val: str):
        lbl = frame.findChild(QLabel, "valLabel")
        if lbl:
            lbl.setText(val)

    def _prev_month(self):
        if self.current_month == 1:
            self.current_month = 12
            self.current_year -= 1
        else:
            self.current_month -= 1
        self.refresh()

    def _next_month(self):
        if self.current_month == 12:
            self.current_month = 1
            self.current_year += 1
        else:
            self.current_month += 1
        self.refresh()

    def _jump_to_today(self):
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_date_str = today.strftime("%Y-%m-%d")
        self.refresh()

    def _on_day_clicked(self, date_str: str):
        self.selected_date_str = date_str
        for d_str, cell in self.day_cells.items():
            cell.set_selected(d_str == date_str)
        self._render_day_inspector()

    def _on_add_on_day_clicked(self):
        self.add_transaction_for_date.emit(self.selected_date_str)
        self.navigate_to.emit("add_tx")

    def _on_combo_month_changed(self):
        val = self.combo_calendar_month.currentData()
        if not val:
            return
        try:
            parts = val.split("-")
            self.current_year = int(parts[0])
            self.current_month = int(parts[1])
            self.refresh()
        except Exception:
            pass

    def refresh(self):
        """Rebuilds monthly calendar grid with daily financial aggregations."""
        target_month_prefix = f"{self.current_year:04d}-{self.current_month:02d}"
        selected_source = self.combo_source.currentData() or "All"

        # Sync month dropdown
        available_months = self.ledger_service.get_available_months(source=selected_source)
        if target_month_prefix not in available_months:
            available_months = sorted(list(set(available_months) | {target_month_prefix}), reverse=True)

        self.combo_calendar_month.blockSignals(True)
        self.combo_calendar_month.clear()
        for m in available_months:
            try:
                dt = datetime.strptime(m, "%Y-%m")
                display_label = dt.strftime("📅 %B %Y")
            except Exception:
                display_label = f"📅 {m}"
            self.combo_calendar_month.addItem(display_label, m)

        idx = self.combo_calendar_month.findData(target_month_prefix)
        if idx >= 0:
            self.combo_calendar_month.setCurrentIndex(idx)
        self.combo_calendar_month.blockSignals(False)

        # Fetch ledger filtered by selected source (All / Account / Cash)
        ledger, _ = self.ledger_service.calculate_ledger(source=selected_source)

        # Group transactions by date
        tx_by_date: Dict[str, List[Transaction]] = defaultdict(list)
        credit_by_date = defaultdict(float)
        debit_by_date = defaultdict(float)

        month_credits = 0.0
        month_debits = 0.0
        month_tx_count = 0

        target_month_prefix = f"{self.current_year:04d}-{self.current_month:02d}"

        for tx in ledger:
            tx_by_date[tx.transaction_date].append(tx)
            if tx.is_credit:
                credit_by_date[tx.transaction_date] += tx.amount
            elif tx.is_debit:
                debit_by_date[tx.transaction_date] += tx.amount

            if tx.transaction_date.startswith(target_month_prefix):
                if tx.is_credit:
                    month_credits += tx.amount
                elif tx.is_debit:
                    month_debits += tx.amount
                month_tx_count += 1

        # Update Month KPI stats
        self._set_mini_stat(self.card_month_income, format_currency(month_credits))
        self._set_mini_stat(self.card_month_expense, format_currency(month_debits))
        net_change = month_credits - month_debits
        self._set_mini_stat(
            self.card_month_net,
            ("+" if net_change > 0 else "") + format_currency(net_change),
        )
        self._set_mini_stat(self.card_month_count, f"{month_tx_count} Entries")

        # Clear existing grid widgets
        while self.grid_days.count():
            item = self.grid_days.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.day_cells.clear()

        # Generate calendar matrix
        cal = calendar.Calendar(firstweekday=calendar.SUNDAY)
        month_dates = cal.monthdatescalendar(self.current_year, self.current_month)

        today_date = date.today()
        is_dark = self.ledger_service.get_settings().theme == "dark"

        for r_idx, week in enumerate(month_dates):
            for c_idx, day_d in enumerate(week):
                d_str = day_d.strftime("%Y-%m-%d")
                is_curr_m = (day_d.month == self.current_month)
                is_today = (day_d == today_date)

                cell = DayCellWidget(day_d, is_current_month=is_curr_m, is_today=is_today, is_dark=is_dark)
                cell.clicked.connect(self._on_day_clicked)

                # Set transaction totals for day
                c_amt = credit_by_date.get(d_str, 0.0)
                d_amt = debit_by_date.get(d_str, 0.0)
                count = len(tx_by_date.get(d_str, []))
                cell.set_day_data(c_amt, d_amt, count)

                if d_str == self.selected_date_str:
                    cell.set_selected(True)

                self.day_cells[d_str] = cell
                self.grid_days.addWidget(cell, r_idx, c_idx)

        self._render_day_inspector()

    def _render_day_inspector(self):
        """Displays transactions and summary for the selected day."""
        try:
            d_obj = datetime.strptime(self.selected_date_str, "%Y-%m-%d")
            self.lbl_selected_date.setText(d_obj.strftime("%A, %d %B %Y"))
        except Exception:
            self.lbl_selected_date.setText(self.selected_date_str)

        selected_source = self.combo_source.currentData() or "All"
        ledger, _ = self.ledger_service.calculate_ledger(source=selected_source)
        day_txs = [t for t in ledger if t.transaction_date == self.selected_date_str]
        self._current_day_txs = day_txs
        valid_ids = {t.transaction_id for t in day_txs if t.transaction_id is not None}
        self.selected_day_tx_ids &= valid_ids

        if not day_txs:
            self.day_table.setRowCount(0)
            self.day_table.hide()
            self.chk_day_select_all.hide()
            self.day_bulk_bar.hide()
            self.lbl_day_empty.show()
            self.lbl_day_summary.setText("No transactions recorded on this date.")
            return

        self.lbl_day_empty.hide()
        self.chk_day_select_all.show()
        self.day_table.show()

        tot_cred = sum(t.amount for t in day_txs if t.is_credit)
        tot_deb = sum(t.amount for t in day_txs if t.is_debit)
        self.lbl_day_summary.setText(
            f"Income: <b style='color:#16A34A;'>+{format_currency(tot_cred)}</b>  |  "
            f"Expenses: <b style='color:#DC2626;'>-{format_currency(tot_deb)}</b>  |  "
            f"Total: {len(day_txs)} txn{'s' if len(day_txs) > 1 else ''}"
        )

        self._populating_day_table = True
        self.day_table.setUpdatesEnabled(False)
        try:
            self.day_table.setRowCount(len(day_txs))

            for row_idx, tx in enumerate(day_txs):
                # 0. Selection Checkbox
                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                chk_item.setData(Qt.UserRole, tx.transaction_id)
                chk_item.setCheckState(Qt.Checked if tx.transaction_id in self.selected_day_tx_ids else Qt.Unchecked)
                self.day_table.setItem(row_idx, 0, chk_item)

                # 1. Source (Account / Cash)
                src_label = "💵 Cash" if tx.is_cash else "🏦 Bank"
                src_item = QTableWidgetItem(src_label)
                src_item.setTextAlignment(Qt.AlignCenter)
                src_font = QFont()
                src_font.setBold(True)
                src_item.setFont(src_font)
                src_item.setForeground(QColor("#D97706" if tx.is_cash else "#2563EB"))
                self.day_table.setItem(row_idx, 1, src_item)

                # 2. Type
                type_item = QTableWidgetItem(tx.transaction_type)
                type_item.setTextAlignment(Qt.AlignCenter)
                type_font = QFont()
                type_font.setBold(True)
                type_item.setFont(type_font)
                type_item.setForeground(QColor("#16A34A" if tx.is_credit else "#DC2626"))
                self.day_table.setItem(row_idx, 2, type_item)

                # 3. Amount
                amt_item = QTableWidgetItem(
                    ("+" if tx.is_credit else "-") + " " + format_currency(tx.amount)
                )
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                amt_font = QFont()
                amt_font.setBold(True)
                amt_item.setFont(amt_font)
                amt_item.setForeground(QColor("#16A34A" if tx.is_credit else "#DC2626"))
                self.day_table.setItem(row_idx, 3, amt_item)

                # 4. Purpose
                purpose_item = QTableWidgetItem(tx.purpose)
                self.day_table.setItem(row_idx, 4, purpose_item)

                # 5. Type of Payment
                pay_item = QTableWidgetItem(tx.payment_type)
                pay_item.setTextAlignment(Qt.AlignCenter)
                self.day_table.setItem(row_idx, 5, pay_item)

                # 6. Category
                cat_item = QTableWidgetItem(tx.category)
                cat_item.setTextAlignment(Qt.AlignCenter)
                self.day_table.setItem(row_idx, 6, cat_item)

                # 7. Net Balance
                net_val = tx.net_balance or 0.0
                net_item = QTableWidgetItem(format_currency(net_val))
                net_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                net_font = QFont()
                net_font.setBold(True)
                net_item.setFont(net_font)
                net_item.setForeground(QColor("#16A34A" if net_val >= 0 else "#DC2626"))
                self.day_table.setItem(row_idx, 7, net_item)

                # 8. Actions (Edit & Delete)
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(4, 4, 4, 4)
                action_layout.setSpacing(6)

                btn_edit = QPushButton("✏️ Edit")
                btn_edit.setProperty("class", "btn-tbl-edit")
                btn_edit.setFixedHeight(28)
                btn_edit.setCursor(Qt.PointingHandCursor)
                btn_edit.setToolTip("Edit transaction")
                btn_edit.clicked.connect(lambda checked=False, tid=tx.transaction_id: self._on_edit_tx(tid))

                btn_del = QPushButton("🗑️")
                btn_del.setProperty("class", "btn-tbl-delete")
                btn_del.setFixedHeight(28)
                btn_del.setCursor(Qt.PointingHandCursor)
                btn_del.setToolTip("Delete Transaction")
                btn_del.clicked.connect(lambda checked=False, t=tx: self._on_delete_tx(t))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_del)
                action_layout.setAlignment(Qt.AlignCenter)
                self.day_table.setCellWidget(row_idx, 8, action_widget)
        finally:
            self.day_table.setUpdatesEnabled(True)
            self._populating_day_table = False

        self._update_day_bulk_bar()

    def _on_day_item_changed(self, item: QTableWidgetItem):
        if self._populating_day_table or item.column() != 0:
            return
        tx_id = item.data(Qt.UserRole)
        if tx_id is None:
            return
        if item.checkState() == Qt.Checked:
            self.selected_day_tx_ids.add(int(tx_id))
        else:
            self.selected_day_tx_ids.discard(int(tx_id))
        self._update_day_bulk_bar()

    def _update_day_bulk_bar(self):
        all_ids = {t.transaction_id for t in self._current_day_txs if t.transaction_id is not None}
        self.chk_day_select_all.blockSignals(True)
        self.chk_day_select_all.setChecked(bool(all_ids) and all_ids.issubset(self.selected_day_tx_ids))
        self.chk_day_select_all.blockSignals(False)

        selected = [t for t in self._current_day_txs if t.transaction_id in self.selected_day_tx_ids]
        if selected:
            self.lbl_day_bulk_summary.setText(format_selection_summary(selected))
            self.day_bulk_bar.show()
        else:
            self.day_bulk_bar.hide()

    def _toggle_day_select_all(self, checked: bool):
        for t in self._current_day_txs:
            if t.transaction_id is None:
                continue
            if checked:
                self.selected_day_tx_ids.add(t.transaction_id)
            else:
                self.selected_day_tx_ids.discard(t.transaction_id)
        self._render_day_inspector()

    def _clear_day_selection(self):
        self.selected_day_tx_ids.clear()
        self._render_day_inspector()

    def _on_day_bulk_update(self):
        selected_ids = [t.transaction_id for t in self._current_day_txs if t.transaction_id in self.selected_day_tx_ids]
        if not selected_ids:
            return
        dlg = BulkUpdateDialog(selected_ids, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_day_bulk_delete(self):
        selected = [t for t in self._current_day_txs if t.transaction_id in self.selected_day_tx_ids]
        if confirm_and_delete_transactions(self, self.ledger_service, selected) > 0:
            self.selected_day_tx_ids.clear()
            self.refresh()
            self.data_changed.emit()

    def _on_table_double_clicked(self, row: int, col: int):
        if col == 0:
            return
        if 0 <= row < len(self._current_day_txs):
            tx_id = self._current_day_txs[row].transaction_id
            if tx_id is not None:
                self._on_edit_tx(tx_id)

    def _on_edit_tx(self, tx_id: int):
        dlg = EditTransactionDialog(tx_id, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_delete_tx(self, tx: Transaction):
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Permanently delete transaction #{tx.s_no}?\n\n"
            f"• Purpose: {tx.purpose}\n"
            f"• Amount: {format_currency(tx.amount)} ({tx.transaction_type})\n\n"
            f"All subsequent balances will be recalculated.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            if self.ledger_service.delete_transaction(tx.transaction_id):
                self.refresh()
                self.data_changed.emit()