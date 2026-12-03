"""
Dashboard view displaying key summary cards with an integrated period selector
(All-Time Lifetime Standing or Month-Wise breakdown) and recent transaction ledger.
"""

from datetime import datetime
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListView,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.formatters import format_currency, format_display_date
from expense_tracker.ui.components.stat_card import StatCard


class DashboardView(QWidget):
    """
    Financial dashboard with:
    - Master Period Dropdown at top (All-Time Lifetime Standing vs Month-Wise)
    - 6 Dynamic KPI Cards that seamlessly adapt to the selected period
    - Recent Transaction Ledger with in-place editing
    """

    navigate_to = Signal(str)  # Signals to switch to other views: "add_tx", "transactions", "analytics"
    data_changed = Signal()

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Smooth Scroll Area so content never cramps on low resolutions or scaling
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; }")

        content_widget = QWidget()
        content_widget.setObjectName("centralWidget")
        main_layout = QVBoxLayout(content_widget)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(20)
        scroll.setWidget(content_widget)
        root_layout.addWidget(scroll)

        # Header section
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        self.title_label = QLabel("Financial Dashboard")
        self.title_label.setProperty("class", "page-title")
        self.subtitle_label = QLabel("Overview of personal and family balances, running ledger, and expenses.")
        self.subtitle_label.setProperty("class", "page-subtitle")

        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Quick action buttons in header
        self.btn_quick_add = QPushButton("➕ Add Transaction")
        self.btn_quick_add.setProperty("class", "btn-primary")
        self.btn_quick_add.setCursor(Qt.PointingHandCursor)
        self.btn_quick_add.clicked.connect(lambda: self.navigate_to.emit("add_tx"))

        self.btn_view_history = QPushButton("📋 Full Ledger")
        self.btn_view_history.setProperty("class", "btn-secondary")
        self.btn_view_history.setCursor(Qt.PointingHandCursor)
        self.btn_view_history.clicked.connect(lambda: self.navigate_to.emit("transactions"))

        self.btn_analytics = QPushButton("📊 Analytics")
        self.btn_analytics.setProperty("class", "btn-secondary")
        self.btn_analytics.setCursor(Qt.PointingHandCursor)
        self.btn_analytics.clicked.connect(lambda: self.navigate_to.emit("analytics"))

        header_layout.addWidget(self.btn_quick_add)
        header_layout.addWidget(self.btn_view_history)
        header_layout.addWidget(self.btn_analytics)

        main_layout.addLayout(header_layout)

        # =========================================================================
        # Top Period Selector Toolbar: All-Time Lifetime Standing vs Month-Wise
        # =========================================================================
        period_bar = QHBoxLayout()
        period_bar.setSpacing(10)

        self.lbl_section_title = QLabel("Financial Position")
        self.lbl_section_title.setProperty("class", "section-title")

        # Previous Month / Period button
        self.btn_prev_period = QPushButton("◀")
        self.btn_prev_period.setProperty("class", "btn-secondary")
        self.btn_prev_period.setFixedWidth(38)
        self.btn_prev_period.setFixedHeight(40)
        self.btn_prev_period.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.btn_prev_period.setCursor(Qt.PointingHandCursor)
        self.btn_prev_period.setToolTip("Previous Month")
        self.btn_prev_period.clicked.connect(self._prev_period)

        # Master Dropdown (All-Time + Individual Months)
        self.combo_period = QComboBox()
        self.combo_period.setObjectName("periodCombo")
        self.combo_period.setView(QListView(self.combo_period))
        self.combo_period.setMinimumWidth(280)
        self.combo_period.setFixedHeight(40)
        self.combo_period.setCursor(Qt.PointingHandCursor)
        self.combo_period.currentIndexChanged.connect(self._on_period_changed)

        # Next Month / Period button
        self.btn_next_period = QPushButton("▶")
        self.btn_next_period.setProperty("class", "btn-secondary")
        self.btn_next_period.setFixedWidth(38)
        self.btn_next_period.setFixedHeight(40)
        self.btn_next_period.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.btn_next_period.setCursor(Qt.PointingHandCursor)
        self.btn_next_period.setToolTip("Next Month")
        self.btn_next_period.clicked.connect(self._next_period)

        # Period Activity Badge
        self.lbl_period_badge = QLabel("All-Time Lifetime Standing")
        self.lbl_period_badge.setObjectName("periodBadge")
        self.lbl_period_badge.setProperty("badgeMode", "all")
        self.lbl_period_badge.setFixedHeight(40)

        period_bar.addWidget(self.lbl_section_title)
        period_bar.addSpacing(6)
        period_bar.addWidget(self.btn_prev_period)
        period_bar.addWidget(self.combo_period)
        period_bar.addWidget(self.btn_next_period)
        period_bar.addWidget(self.lbl_period_badge)
        period_bar.addStretch()

        main_layout.addLayout(period_bar)

        # =========================================================================
        # The 8 Primary KPI Summary Cards (Dynamically adapt to selected period)
        # =========================================================================
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)
        for col in range(3):
            kpi_grid.setColumnStretch(col, 1)

        self.card_1 = StatCard(
            title="Initial Balance",
            value="₹0.00",
            subtitle="Starting balance",
            color_theme="balance",
        )
        self.card_2 = StatCard(
            title="Total Credits",
            value="₹0.00",
            subtitle="All recorded income",
            color_theme="credit",
        )
        self.card_3 = StatCard(
            title="Total Debits",
            value="₹0.00",
            subtitle="All expenses incurred",
            color_theme="debit",
        )
        self.card_4 = StatCard(
            title="Current Net Balance",
            value="₹0.00",
            subtitle="Real-time running balance",
            color_theme="balance",
            is_prominent=True,
        )
        self.card_5 = StatCard(
            title="Personal",
            value="₹0.00",
            subtitle="Personal payment type",
            color_theme="neutral",
        )
        self.card_6 = StatCard(
            title="Family",
            value="₹0.00",
            subtitle="Family payment type",
            color_theme="neutral",
        )
        self.card_7 = StatCard(
            title="Grandparent's Family",
            value="₹0.00",
            subtitle="Grandparent's payment type",
            color_theme="neutral",
        )
        self.card_8 = StatCard(
            title="Top Category",
            value="None",
            subtitle="Highest spending category",
            color_theme="neutral",
        )
        self.card_9 = StatCard(
            title="Activity Summary",
            value="0 Entries",
            subtitle="Recorded transactions",
            color_theme="balance",
        )

        kpi_grid.addWidget(self.card_1, 0, 0)
        kpi_grid.addWidget(self.card_2, 0, 1)
        kpi_grid.addWidget(self.card_3, 0, 2)
        kpi_grid.addWidget(self.card_4, 1, 0)
        kpi_grid.addWidget(self.card_5, 1, 1)
        kpi_grid.addWidget(self.card_6, 1, 2)
        kpi_grid.addWidget(self.card_7, 2, 0)
        kpi_grid.addWidget(self.card_8, 2, 1)
        kpi_grid.addWidget(self.card_9, 2, 2)

        main_layout.addLayout(kpi_grid)

        # =========================================================================
        # Recent Transactions Section
        # =========================================================================
        recent_box = QVBoxLayout()
        recent_box.setSpacing(8)

        table_header_layout = QHBoxLayout()
        recent_title = QLabel("Recent Transactions")
        recent_title.setProperty("class", "section-title")
        table_header_layout.addWidget(recent_title)
        table_header_layout.addStretch()

        view_all_btn = QPushButton("View All Transactions →")
        view_all_btn.setProperty("class", "btn-action")
        view_all_btn.setCursor(Qt.PointingHandCursor)
        view_all_btn.clicked.connect(lambda: self.navigate_to.emit("transactions"))
        table_header_layout.addWidget(view_all_btn)

        recent_box.addLayout(table_header_layout)

        # Recent transactions table
        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "S.No",
            "Date",
            "Amount",
            "Type",
            "Purpose",
            "Type of Payment",
            "Category",
            "Previous Balance",
            "Net Balance",
            "Actions",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setShowGrid(False)
        self.table.cellDoubleClicked.connect(self._on_table_double_clicked)
        self.table.setMinimumHeight(340)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(9, QHeaderView.Fixed)
        self.table.setColumnWidth(9, 95)

        recent_box.addWidget(self.table)
        main_layout.addLayout(recent_box)

        # Empty state label
        self.empty_label = QLabel("No transactions yet. Click 'Add Transaction' above to record your first entry.")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color: #64748B; padding: 30px; font-style: italic;")
        self.empty_label.hide()
        recent_box.addWidget(self.empty_label)

    def refresh(self):
        """Populate period dropdown and refresh cards according to selected period."""
        available_months = self.ledger_service.get_available_months()
        current_selection = self.combo_period.currentData() or "all"

        self.combo_period.blockSignals(True)
        self.combo_period.clear()

        # Option 1: All-Time Lifetime Standing
        self.combo_period.addItem("🌟 All-Time Lifetime Standing", "all")

        # Option 2..N: Individual Months
        for m in available_months:
            try:
                dt = datetime.strptime(m, "%Y-%m")
                display_label = dt.strftime("📅 %B %Y")
            except Exception:
                display_label = f"📅 {m}"
            self.combo_period.addItem(display_label, m)

        # Restore previous selection if still available
        idx = self.combo_period.findData(current_selection)
        if idx >= 0:
            self.combo_period.setCurrentIndex(idx)
        else:
            self.combo_period.setCurrentIndex(0)
        self.combo_period.blockSignals(False)

        # Update cards for currently selected period
        self._update_cards_for_period()
        self._reload_recent_table()

    def _on_period_changed(self):
        self._update_cards_for_period()

    def _prev_period(self):
        idx = self.combo_period.currentIndex()
        if idx < self.combo_period.count() - 1:
            self.combo_period.setCurrentIndex(idx + 1)

    def _next_period(self):
        idx = self.combo_period.currentIndex()
        if idx > 0:
            self.combo_period.setCurrentIndex(idx - 1)

    def _update_cards_for_period(self):
        selected = self.combo_period.currentData() or "all"

        if selected == "all":
            # =================================================================
            # MODE A: All-Time Lifetime Overview
            # =================================================================
            summary = self.ledger_service.get_dashboard_summary()

            self.lbl_period_badge.setText(f"{summary['total_transactions']} total transactions (All-Time)")
            self.lbl_period_badge.setProperty("badgeMode", "all")
            self.lbl_period_badge.style().unpolish(self.lbl_period_badge)
            self.lbl_period_badge.style().polish(self.lbl_period_badge)

            # Card 1: Initial Balance
            self.card_1.update_card(
                title="Initial Balance",
                value=format_currency(summary["initial_balance"]),
                subtitle="Starting base balance",
                theme="balance",
            )
            # Card 2: Total Credits
            self.card_2.update_card(
                title="Total Credits",
                value=format_currency(summary["total_credits"]),
                subtitle=f"{summary['total_transactions']} total records",
                theme="credit",
            )
            # Card 3: Total Debits
            self.card_3.update_card(
                title="Total Debits",
                value=format_currency(summary["total_debits"]),
                subtitle=f"Personal: {format_currency(summary['total_personal_expenses'])}",
                theme="debit",
            )
            # Card 4: Current Net Balance
            self.card_4.update_card(
                title="Current Net Balance",
                value=format_currency(summary["current_net_balance"]),
                subtitle="Real-time live standing",
                theme="balance",
            )
            # Card 5: Personal Expenses
            self.card_5.update_card(
                title="Personal",
                value=format_currency(summary["total_personal_expenses"]),
                subtitle=f"Income: {format_currency(summary['total_personal_credits'])}",
                theme="neutral",
            )
            # Card 6: Family Expenses
            self.card_6.update_card(
                title="Family",
                value=format_currency(summary["total_family_expenses"]),
                subtitle=f"Income: {format_currency(summary['total_family_credits'])}",
                theme="neutral",
            )
            # Card 7: Grandparent's Family Expenses
            self.card_7.update_card(
                title="Grandparent's Family",
                value=format_currency(summary["total_grandparents_expenses"]),
                subtitle=f"Income: {format_currency(summary['total_grandparents_credits'])}",
                theme="neutral",
            )
            # Card 8: Top Spending Category
            top_name = summary.get("top_category_name", "None")
            top_amt = summary.get("top_category_amount", 0.0)
            self.card_8.update_card(
                title=f"Top: {top_name}",
                value=format_currency(top_amt),
                subtitle="Highest spend category",
                theme="neutral",
            )
            # Card 9: Net Cash Flow / Entries
            net_flow = summary["total_credits"] - summary["total_debits"]
            flow_sign = "+" if net_flow > 0 else ""
            self.card_9.update_card(
                title="Net Cash Flow",
                value=f"{flow_sign}{format_currency(net_flow)}",
                subtitle=f"{summary['total_transactions']} total entries",
                theme="credit" if net_flow >= 0 else "debit",
            )

        else:
            # =================================================================
            # MODE B: Specific Month-Wise Performance
            # =================================================================
            m_summary = self.ledger_service.get_monthly_summary(selected)

            cnt = m_summary["transaction_count"]
            self.lbl_period_badge.setText(f"{cnt} transactions in {m_summary['month_name']}")
            self.lbl_period_badge.setProperty("badgeMode", "month")
            self.lbl_period_badge.style().unpolish(self.lbl_period_badge)
            self.lbl_period_badge.style().polish(self.lbl_period_badge)

            # Card 1: Month Starting Balance
            self.card_1.update_card(
                title="Starting Balance",
                value=format_currency(m_summary["opening_balance"]),
                subtitle="Balance at start of month",
                theme="balance",
            )

            # Card 2: Month Credits
            self.card_2.update_card(
                title="Month Credits",
                value="+" + format_currency(m_summary["total_credits"]),
                subtitle=f"{m_summary['credit_count']} credit transactions",
                theme="credit",
            )

            # Card 3: Month Debits
            self.card_3.update_card(
                title="Month Debits",
                value="-" + format_currency(m_summary["total_debits"]),
                subtitle=f"{m_summary['debit_count']} debit transactions",
                theme="debit",
            )

            # Card 4: Month Closing Net Balance with Cash Flow surplus/deficit
            flow = m_summary["net_cash_flow"]
            flow_sign = "+" if flow > 0 else ("-" if flow < 0 else "")
            flow_label = "Surplus" if flow >= 0 else "Deficit"
            flow_sub = f"Cash Flow: {flow_sign}{format_currency(abs(flow))} ({flow_label})"
            self.card_4.update_card(
                title="Month Net Balance",
                value=format_currency(m_summary["closing_balance"]),
                subtitle=flow_sub,
                theme="balance",
            )

            # Card 5: Month Personal Expenses (% of month's expenses)
            p_pct = m_summary["personal_pct"]
            self.card_5.update_card(
                title="Personal",
                value=format_currency(m_summary["total_personal_expenses"]),
                subtitle=f"{p_pct}% of month's expenses",
                theme="neutral",
            )

            # Card 6: Month Family Expenses (% of month's expenses)
            f_pct = m_summary["family_pct"]
            self.card_6.update_card(
                title="Family",
                value=format_currency(m_summary["total_family_expenses"]),
                subtitle=f"{f_pct}% of month's expenses",
                theme="neutral",
            )

            # Card 7: Month Grandparent's Family Expenses
            g_pct = m_summary["grandparents_pct"]
            self.card_7.update_card(
                title="Grandparent's Family",
                value=format_currency(m_summary["total_grandparents_expenses"]),
                subtitle=f"{g_pct}% of month's expenses",
                theme="neutral",
            )

            # Card 8: Month Top Category
            top_name = m_summary.get("top_category_name", "None")
            top_amt = m_summary.get("top_category_amount", 0.0)
            self.card_8.update_card(
                title=f"Top: {top_name}",
                value=format_currency(top_amt),
                subtitle="Top month category",
                theme="neutral",
            )
            # Card 9: Month Activity
            self.card_9.update_card(
                title="Month Entries",
                value=f"{cnt} Txns",
                subtitle=f"{m_summary['credit_count']} credits, {m_summary['debit_count']} debits",
                theme="balance",
            )

    def _reload_recent_table(self):
        ledger, _ = self.ledger_service.calculate_ledger()
        recent_txs = list(reversed(ledger))[:8]  # Latest first

        if not recent_txs:
            self.table.setRowCount(0)
            self.table.hide()
            self.empty_label.show()
            return

        self.empty_label.hide()
        self.table.show()
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(recent_txs))

            for row_idx, tx in enumerate(recent_txs):
                # S.No
                sno_item = QTableWidgetItem(str(tx.s_no))
                sno_item.setData(Qt.UserRole, tx.transaction_id)
                sno_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 0, sno_item)

                # Date
                date_item = QTableWidgetItem(format_display_date(tx.transaction_date))
                date_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 1, date_item)

                # Amount
                amt_str = ("+ " if tx.is_credit else "- ") + format_currency(tx.amount)
                amt_item = QTableWidgetItem(amt_str)
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                amt_font = QFont()
                amt_font.setBold(True)
                amt_item.setFont(amt_font)
                if tx.is_credit:
                    amt_item.setForeground(QColor("#16A34A"))
                else:
                    amt_item.setForeground(QColor("#DC2626"))
                self.table.setItem(row_idx, 2, amt_item)

                # Type
                type_item = QTableWidgetItem(tx.transaction_type)
                type_item.setTextAlignment(Qt.AlignCenter)
                if tx.is_credit:
                    type_item.setForeground(QColor("#16A34A"))
                else:
                    type_item.setForeground(QColor("#DC2626"))
                self.table.setItem(row_idx, 3, type_item)

                # Purpose
                purpose_item = QTableWidgetItem(tx.purpose)
                self.table.setItem(row_idx, 4, purpose_item)

                # Type of Payment
                pay_item = QTableWidgetItem(tx.payment_type)
                pay_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 5, pay_item)

                # Category
                cat_item = QTableWidgetItem(tx.category)
                cat_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 6, cat_item)

                # Previous Balance
                prev_item = QTableWidgetItem(format_currency(tx.previous_balance or 0.0))
                prev_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row_idx, 7, prev_item)

                # Net Balance
                net_val = tx.net_balance or 0.0
                net_item = QTableWidgetItem(format_currency(net_val))
                net_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                net_font = QFont()
                net_font.setBold(True)
                net_item.setFont(net_font)
                if net_val >= 0:
                    net_item.setForeground(QColor("#16A34A"))
                else:
                    net_item.setForeground(QColor("#DC2626"))
                self.table.setItem(row_idx, 8, net_item)

                # Actions
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(4, 4, 4, 4)
                action_layout.setSpacing(0)
                btn_edit = QPushButton("✏️ Edit")
                btn_edit.setProperty("class", "btn-tbl-edit")
                btn_edit.setFixedHeight(28)
                btn_edit.setCursor(Qt.PointingHandCursor)
                btn_edit.clicked.connect(lambda checked=False, tid=tx.transaction_id: self._on_edit_clicked(tid))
                action_layout.addWidget(btn_edit)
                action_layout.setAlignment(Qt.AlignCenter)
                self.table.setCellWidget(row_idx, 9, action_widget)
        finally:
            self.table.setUpdatesEnabled(True)

    def _on_edit_clicked(self, tx_id: int):
        from expense_tracker.ui.components.edit_dialog import EditTransactionDialog
        dlg = EditTransactionDialog(tx_id, self.ledger_service, self)
        if dlg.exec():
            self.refresh()
            self.data_changed.emit()

    def _on_table_double_clicked(self, row: int, col: int):
        item = self.table.item(row, 0)
        tx_id = item.data(Qt.UserRole) if item is not None else None
        if tx_id is not None:
            self._on_edit_clicked(int(tx_id))
