"""
Interactive financial analytics and visualization page using Matplotlib and Qt.
"""

import calendar
from datetime import datetime
from typing import Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListView,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import numpy as np

from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.formatters import format_currency, format_inr_number
from expense_tracker.ui.components.stat_card import StatCard


class MplCanvas(FigureCanvas):
    """Matplotlib canvas configured for clean Qt embedding."""

    def __init__(self, width=6, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor="#FFFFFF")
        super().__init__(self.fig)
        self.setParent(None)


class AnalyticsView(QWidget):
    """
    Analytics View containing:
    1. Monthly Income vs Expenses (bar chart)
    2. Personal vs Family Expenses (pie chart)
    3. Monthly Expense Trends (line chart)
    4. Monthly Credit Trends (line chart)
    5. Current Balance Trend (running balance over time)
    Includes date-range filtering.
    """

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self._cached_analytics_data = None
        self._dirty_tabs = {0, 1, 2, 3, 4, 5}
        self._init_ui()

    def mark_all_tabs_dirty(self):
        self._dirty_tabs = {0, 1, 2, 3, 4, 5}

    def _init_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # Complete-page Scroll Area covering header, filters, cards, and charts
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.NoFrame)
        self.page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.page_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.page_container = QWidget()
        self.page_container.setStyleSheet("background: transparent;")
        self.page_layout = QVBoxLayout(self.page_container)
        self.page_layout.setContentsMargins(20, 14, 20, 20)
        self.page_layout.setSpacing(10)

        # Header Title (Index 0)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        self.title_label = QLabel("Financial Analytics & Trends")
        self.title_label.setProperty("class", "page-title")
        self.subtitle_label = QLabel(
            "Visual breakdown of Account and Cash income, expenses, categories, and balance progression."
        )
        self.subtitle_label.setProperty("class", "page-subtitle")

        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        self.page_layout.addLayout(title_box)

        # Compact Period & Date Range Filter Bar Card (Index 1)
        self.filter_card = QFrame()
        self.filter_card.setProperty("class", "stat-card")
        self.filter_card.setProperty("compactCard", True)
        filter_outer = QVBoxLayout(self.filter_card)
        filter_outer.setContentsMargins(10, 8, 10, 8)
        filter_outer.setSpacing(6)

        # Row 0: Quick-access Period Mode Buttons (All Time / Monthly / Yearly / Custom)
        row_quick_modes = QHBoxLayout()
        row_quick_modes.setSpacing(6)
        self._period_mode_group = QButtonGroup(self)
        self._period_mode_group.setExclusive(True)
        self._mode_buttons = {}
        row_quick_modes.addStretch()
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
            row_quick_modes.addWidget(btn)
        row_quick_modes.addStretch()

        self.btn_mode_all = self._mode_buttons["all"]
        self.btn_mode_monthly = self._mode_buttons["monthly"]
        self.btn_mode_yearly = self._mode_buttons["yearly"]
        self.btn_mode_custom = self._mode_buttons["custom"]

        # Row 1: Period Mode + Value Selector + Source (Centered neatly)
        row_period = QHBoxLayout()
        row_period.setSpacing(8)

        lbl_period = QLabel("Period:")
        lbl_period.setProperty("class", "filter-label")
        self.combo_period_mode = QComboBox()
        self.combo_period_mode.setView(QListView(self.combo_period_mode))
        self.combo_period_mode.setMinimumWidth(155)
        self.combo_period_mode.addItem("🌟 All Time", "all")
        self.combo_period_mode.addItem("📅 Monthly", "monthly")
        self.combo_period_mode.addItem("🗓️ Yearly", "yearly")
        self.combo_period_mode.addItem("🎯 Custom Range", "custom")
        self.combo_period_mode.currentIndexChanged.connect(self._on_period_mode_changed)

        self.combo_period_value = QComboBox()
        self.combo_period_value.setView(QListView(self.combo_period_value))
        self.combo_period_value.setMinimumWidth(205)
        self.combo_period_value.currentIndexChanged.connect(self._on_filter_changed)
        self.combo_period_value.hide()

        lbl_source = QLabel("Source:")
        lbl_source.setProperty("class", "filter-label")
        self.combo_source = QComboBox()
        self.combo_source.setView(QListView(self.combo_source))
        self.combo_source.setMinimumWidth(175)
        self.combo_source.addItem("📊 All (Account + Cash)", "All")
        self.combo_source.addItem("🏦 Bank Account Only", "Account")
        self.combo_source.addItem("💵 Cash Wallet Only", "Cash")
        self.combo_source.currentIndexChanged.connect(self._on_source_changed)

        row_period.addStretch()
        row_period.addWidget(lbl_period)
        row_period.addWidget(self.combo_period_mode)
        row_period.addWidget(self.combo_period_value)
        row_period.addSpacing(8)
        row_period.addWidget(lbl_source)
        row_period.addWidget(self.combo_source)
        row_period.addStretch()

        # Row 2: Explicit Date Range Picker Controls (Centered neatly)
        row_dates = QHBoxLayout()
        row_dates.setSpacing(8)

        self.chk_range = QPushButton("📅 Date Range: All Time")
        self.chk_range.setCheckable(True)
        self.chk_range.setProperty("class", "btn-secondary")
        self.chk_range.clicked.connect(self._toggle_date_filter)

        lbl_from = QLabel("From:")
        lbl_from.setProperty("class", "filter-label")
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-6))
        self.date_from.setEnabled(False)
        self.date_from.dateChanged.connect(self._on_date_changed)

        lbl_to = QLabel("To:")
        lbl_to.setProperty("class", "filter-label")
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setEnabled(False)
        self.date_to.dateChanged.connect(self._on_date_changed)

        btn_reset = QPushButton("Reset Filters")
        btn_reset.setProperty("class", "btn-action")
        btn_reset.clicked.connect(self._reset_range)

        row_dates.addStretch()
        row_dates.addWidget(self.chk_range)
        row_dates.addWidget(lbl_from)
        row_dates.addWidget(self.date_from)
        row_dates.addWidget(lbl_to)
        row_dates.addWidget(self.date_to)
        row_dates.addWidget(btn_reset)
        row_dates.addStretch()

        filter_outer.addLayout(row_quick_modes)
        filter_outer.addLayout(row_period)
        filter_outer.addLayout(row_dates)
        self.page_layout.addWidget(self.filter_card)

        # Compact Stats Summary Cards Row (Index 2 — directly below Date Filter)
        self.stats_row_widget = QWidget()
        stats_outer = QVBoxLayout(self.stats_row_widget)
        stats_outer.setContentsMargins(0, 0, 0, 0)
        stats_outer.setSpacing(6)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(10)

        self.card_stat_income = StatCard("Total Income (Credits)", "₹0.00", "Selected period credits", color_theme="credit", compact=True)
        self.card_stat_expenses = StatCard("Total Expenses (Debits)", "₹0.00", "Selected period debits", color_theme="debit", compact=True)
        self.card_stat_net = StatCard("Net Savings / Flow", "₹0.00", "Income minus expenses", color_theme="balance", compact=True)
        self.card_stat_volume = StatCard("Transactions", "0 Entries", "Active filter scope", color_theme="balance", compact=True)

        for card in (self.card_stat_income, self.card_stat_expenses, self.card_stat_net, self.card_stat_volume):
            card.setMaximumHeight(82)
            cards_layout.addWidget(card, stretch=1)
        stats_outer.addLayout(cards_layout)

        self.lbl_period_stats = QLabel("Period Stats: Calculating...")
        self.lbl_period_stats.setProperty("class", "stat-sub")
        self.lbl_period_stats.setAlignment(Qt.AlignCenter)
        self.lbl_period_stats.setWordWrap(True)
        stats_outer.addWidget(self.lbl_period_stats)

        self.page_layout.addWidget(self.stats_row_widget)

        # Centered Tab Widget for Charts & Detailed Breakdown Tables (Index 3)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("QTabWidget::tab-bar { alignment: center; }")
        self.tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.MinimumExpanding)
        self.tabs.setMinimumHeight(640)

        # Tab 1: Overview & Period Breakdown
        self.tab_overview = QWidget()
        tab1_inner = self._init_tab_layout(self.tab_overview)
        tab1_charts = QHBoxLayout()
        tab1_charts.setSpacing(12)

        self.canvas_income_expense = MplCanvas(width=6.0, height=4.2)
        self.canvas_income_expense.setMinimumHeight(335)
        self.canvas_personal_family = MplCanvas(width=4.6, height=4.2)
        self.canvas_personal_family.setMinimumHeight(335)

        tab1_charts.addWidget(
            self._wrap_in_card(
                "Income vs Expenses Comparison",
                "Period inflow versus outflow across active filter",
                self.canvas_income_expense,
            ),
            stretch=3,
        )
        tab1_charts.addWidget(
            self._wrap_in_card(
                "Payment Type Expense Split",
                "Personal, Family & Grandparent's share of spending",
                self.canvas_personal_family,
            ),
            stretch=2,
        )
        tab1_inner.addLayout(tab1_charts)

        self.overview_period_table = self._setup_summary_table(
            [
                "Period",
                "Income (₹)",
                "Credit Txns",
                "Expenses (₹)",
                "Debit Txns",
                "Net Flow (₹)",
                "Savings Rate",
            ],
            min_height=190,
        )
        tab1_inner.addWidget(
            self._wrap_in_card(
                "Period-by-Period Financial Breakdown",
                "Credits, debits, transaction counts, net cash flow and savings rate per period",
                self.overview_period_table,
            )
        )
        tab1_inner.addStretch()
        self.tabs.addTab(self.tab_overview, "📊 Income vs Expenses & Payment Split")

        # Tab 2: Credits vs Debits by Type of Payment
        self.tab_payment_comparison = QWidget()
        tab_pay_inner = self._init_tab_layout(self.tab_payment_comparison)

        pay_charts_row = QHBoxLayout()
        pay_charts_row.setSpacing(12)
        self.canvas_payment_credits_debits = MplCanvas(width=5.8, height=4.0)
        self.canvas_payment_credits_debits.setMinimumHeight(335)
        self.canvas_payment_net = MplCanvas(width=5.2, height=4.0)
        self.canvas_payment_net.setMinimumHeight(335)

        pay_charts_row.addWidget(
            self._wrap_in_card(
                "Credits vs Debits by Payment Type",
                "Grouped inflow and outflow across payment categories",
                self.canvas_payment_credits_debits,
            ),
            stretch=5,
        )
        pay_charts_row.addWidget(
            self._wrap_in_card(
                "Net Cash Flow by Payment Type",
                "Net surplus or deficit generated within each scope",
                self.canvas_payment_net,
            ),
            stretch=4,
        )
        tab_pay_inner.addLayout(pay_charts_row)

        self.payment_breakdown_table = self._setup_summary_table(
            [
                "Type of Payment",
                "Credits (₹)",
                "Credit Txns",
                "Debits (₹)",
                "Debit Txns",
                "Net Cash Flow (₹)",
                "Expense Share",
            ],
            fixed_height=145,
        )
        tab_pay_inner.addWidget(
            self._wrap_in_card(
                "Detailed Payment Type Breakdown",
                "Transaction counts, cash flows and expense proportions by payment type",
                self.payment_breakdown_table,
            )
        )
        tab_pay_inner.addStretch()
        self.tabs.addTab(self.tab_payment_comparison, "💳 Credits vs Debits by Payment Type")

        # Tab 3: Category Breakdown (Chart + Detailed Ledger Table side-by-side)
        self.tab_categories = QWidget()
        tab_cat_inner = self._init_tab_layout(self.tab_categories)
        cat_split = QHBoxLayout()
        cat_split.setSpacing(12)

        self.canvas_categories = MplCanvas(width=6.6, height=4.8)
        self.canvas_categories.setMinimumHeight(400)
        self.category_breakdown_table = self._setup_summary_table(
            ["Category", "Expenses (₹)", "Txns", "Share", "Avg / Txn (₹)"],
            min_height=400,
        )

        cat_split.addWidget(
            self._wrap_in_card(
                "Expenses by Real-Life Category",
                "Ranked category spending distribution with share percentages",
                self.canvas_categories,
            ),
            stretch=3,
        )
        cat_split.addWidget(
            self._wrap_in_card(
                "Category Expense Ledger",
                "Total spend, transaction count, expense share & average ticket size",
                self.category_breakdown_table,
            ),
            stretch=2,
        )
        tab_cat_inner.addLayout(cat_split, stretch=1)
        self.tabs.addTab(self.tab_categories, "🏷️ Category Breakdown")

        # Tab 4: Balance Trend Trajectory + Milestone Strip
        self.tab_balance = QWidget()
        tab_bal_inner = self._init_tab_layout(self.tab_balance)

        bal_cards_row = QHBoxLayout()
        bal_cards_row.setSpacing(10)
        self.card_bal_start = StatCard("Starting Balance", "₹0.00", "Opening point", color_theme="balance", compact=True)
        self.card_bal_peak = StatCard("Peak Balance", "₹0.00", "Highest point", color_theme="credit", compact=True)
        self.card_bal_low = StatCard("Lowest Balance", "₹0.00", "Minimum point", color_theme="debit", compact=True)
        self.card_bal_end = StatCard("Ending Balance", "₹0.00", "Closing point", color_theme="balance", compact=True)
        for c in (self.card_bal_start, self.card_bal_peak, self.card_bal_low, self.card_bal_end):
            c.setMaximumHeight(82)
            bal_cards_row.addWidget(c, stretch=1)
        tab_bal_inner.addLayout(bal_cards_row)

        self.canvas_balance_trend = MplCanvas(width=10, height=4.6)
        self.canvas_balance_trend.setMinimumHeight(370)
        tab_bal_inner.addWidget(
            self._wrap_in_card(
                "Running Net Balance Trajectory",
                "Chronological balance progression with opening baseline, peak and lowest markers",
                self.canvas_balance_trend,
            ),
            stretch=1,
        )
        self.tabs.addTab(self.tab_balance, "📈 Current Balance Trend Over Time")

        # Tab 5: Expense & Credit Trends + Summary Strip
        self.tab_trends = QWidget()
        tab_trends_inner = self._init_tab_layout(self.tab_trends)

        trend_cards_row = QHBoxLayout()
        trend_cards_row.setSpacing(10)
        self.card_trend_avg_exp = StatCard("Avg Expense / Period", "₹0.00", "Across active periods", color_theme="debit", compact=True)
        self.card_trend_peak_exp = StatCard("Peak Expense Period", "₹0.00", "Highest outflow", color_theme="debit", compact=True)
        self.card_trend_avg_inc = StatCard("Avg Income / Period", "₹0.00", "Across active periods", color_theme="credit", compact=True)
        self.card_trend_peak_inc = StatCard("Peak Income Period", "₹0.00", "Highest inflow", color_theme="credit", compact=True)
        for c in (self.card_trend_avg_exp, self.card_trend_peak_exp, self.card_trend_avg_inc, self.card_trend_peak_inc):
            c.setMaximumHeight(82)
            trend_cards_row.addWidget(c, stretch=1)
        tab_trends_inner.addLayout(trend_cards_row)

        trends_charts_row = QHBoxLayout()
        trends_charts_row.setSpacing(12)
        self.canvas_expense_trend = MplCanvas(width=5.4, height=4.2)
        self.canvas_expense_trend.setMinimumHeight(350)
        self.canvas_credit_trend = MplCanvas(width=5.4, height=4.2)
        self.canvas_credit_trend.setMinimumHeight(350)
        trends_charts_row.addWidget(
            self._wrap_in_card(
                "Expense Trend Over Time",
                "Period debit trajectory with average reference line",
                self.canvas_expense_trend,
            ),
            stretch=1,
        )
        trends_charts_row.addWidget(
            self._wrap_in_card(
                "Income / Credit Trend Over Time",
                "Period credit trajectory with average reference line",
                self.canvas_credit_trend,
            ),
            stretch=1,
        )
        tab_trends_inner.addLayout(trends_charts_row, stretch=1)
        self.tabs.addTab(self.tab_trends, "📉 Expense & Credit Trends")

        # Tab 6: Account vs Cash Comparison
        self.tab_source_comparison = QWidget()
        tab_src_inner = self._init_tab_layout(self.tab_source_comparison)

        src_charts_row = QHBoxLayout()
        src_charts_row.setSpacing(12)
        self.canvas_source_bars = MplCanvas(width=5.8, height=4.0)
        self.canvas_source_bars.setMinimumHeight(335)
        self.canvas_source_donut = MplCanvas(width=4.6, height=4.0)
        self.canvas_source_donut.setMinimumHeight(335)
        src_charts_row.addWidget(
            self._wrap_in_card(
                "Bank Account vs Cash Expenses",
                "Period spending comparison across Bank Account and Cash Wallet",
                self.canvas_source_bars,
            ),
            stretch=5,
        )
        src_charts_row.addWidget(
            self._wrap_in_card(
                "Expense Share: Account vs Cash",
                "Share of total expenditure funded by each wallet",
                self.canvas_source_donut,
            ),
            stretch=4,
        )
        tab_src_inner.addLayout(src_charts_row)

        self.source_breakdown_table = self._setup_summary_table(
            [
                "Source",
                "Credits (₹)",
                "Credit Txns",
                "Debits (₹)",
                "Debit Txns",
                "Net Cash Flow (₹)",
                "Expense Share",
            ],
            fixed_height=112,
        )
        tab_src_inner.addWidget(
            self._wrap_in_card(
                "Bank Account vs Cash Wallet Summary",
                "Inflows, outflows, counts and net balance impact per funding source",
                self.source_breakdown_table,
            )
        )
        tab_src_inner.addStretch()
        self.tabs.addTab(self.tab_source_comparison, "💵 Account vs Cash")

        self.page_layout.addWidget(self.tabs, stretch=1)
        self.page_scroll.setWidget(self.page_container)
        outer_layout.addWidget(self.page_scroll)
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def _init_tab_layout(self, tab_widget: QWidget, inner_spacing: int = 12) -> QVBoxLayout:
        """Create a centered, balanced layout inside each tab pane (scrolled by page_scroll)."""
        lay = QVBoxLayout(tab_widget)
        lay.setContentsMargins(10, 12, 10, 12)
        lay.setSpacing(inner_spacing)
        return lay

    def _wrap_in_card(self, title: str, subtitle: str, body: QWidget) -> QFrame:
        """Frame a chart or table cleanly inside a compact centered card container."""
        card = QFrame()
        card.setProperty("class", "stat-card")
        card.setProperty("compactCard", True)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(4)

        hdr = QLabel(title)
        hdr.setProperty("class", "section-title")
        hdr.setAlignment(Qt.AlignCenter)
        hdr.setStyleSheet("font-size: 13px; margin: 0px;")
        sub = QLabel(subtitle)
        sub.setProperty("class", "stat-sub-compact")
        sub.setAlignment(Qt.AlignCenter)
        sub.setWordWrap(True)

        lay.addWidget(hdr)
        lay.addWidget(sub)
        lay.addWidget(body, stretch=1)
        return card

    def _setup_summary_table(
        self,
        headers: list[str],
        min_height: int = 150,
        fixed_height: Optional[int] = None,
    ) -> QTableWidget:
        """Construct a consistently formatted read-only analytics summary table."""
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(34)
        table.setShowGrid(False)
        if fixed_height is not None:
            table.setFixedHeight(fixed_height)
        else:
            table.setMinimumHeight(min_height)
        hdr = table.horizontalHeader()
        for col_idx in range(len(headers)):
            hdr.setSectionResizeMode(col_idx, QHeaderView.Stretch)
        return table

    def _make_item(
        self,
        text: str,
        align: Qt.AlignmentFlag = Qt.AlignLeft | Qt.AlignVCenter,
        bold: bool = False,
        color: Optional[str] = None,
    ) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(align)
        if bold:
            font = QFont()
            font.setBold(True)
            item.setFont(font)
        if color:
            item.setForeground(QColor(color))
        return item

    def _populate_cashflow_table(self, table: QTableWidget, rows: list[dict]):
        """Populate any 7-column cashflow breakdown table consistently."""
        table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            is_total = row.get("is_total", False)
            net_val = row["net"]
            net_prefix = "+" if net_val > 0 else ("-" if net_val < 0 else "")
            net_color = "#16A34A" if net_val >= 0 else "#DC2626"

            table.setItem(r_idx, 0, self._make_item(row["label"], bold=True))
            table.setItem(
                r_idx,
                1,
                self._make_item("+" + format_currency(row["credits"]), Qt.AlignRight | Qt.AlignVCenter, bold=True, color="#16A34A"),
            )
            table.setItem(r_idx, 2, self._make_item(str(row["credit_count"]), Qt.AlignCenter, bold=is_total))
            table.setItem(
                r_idx,
                3,
                self._make_item("-" + format_currency(row["debits"]), Qt.AlignRight | Qt.AlignVCenter, bold=True, color="#DC2626"),
            )
            table.setItem(r_idx, 4, self._make_item(str(row["debit_count"]), Qt.AlignCenter, bold=is_total))
            table.setItem(
                r_idx,
                5,
                self._make_item(f"{net_prefix}{format_currency(abs(net_val))}", Qt.AlignRight | Qt.AlignVCenter, bold=True, color=net_color),
            )
            table.setItem(r_idx, 6, self._make_item(row["last_col"], Qt.AlignCenter, bold=is_total))

    def _style_axis(self, ax, tc: dict, title: str, *, y_currency: bool = True, title_size: int = 11, pad: int = 18):
        """Apply uniform styling, gridlines, spines and currency formatting to a chart axis."""
        ax.set_facecolor(tc["bg"])
        ax.set_title(title, fontsize=title_size, fontweight="bold", color=tc["title"], pad=pad)
        ax.tick_params(axis="y", colors=tc["text"], labelsize=8.5)
        ax.tick_params(axis="x", colors=tc["text"])
        ax.yaxis.grid(True, linestyle="--", alpha=0.4, color=tc["grid"])
        ax.set_axisbelow(True)
        if y_currency:
            ax.yaxis.set_major_formatter(lambda val, pos: f"₹{val:,.0f}")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(tc["grid"])
        ax.spines["bottom"].set_color(tc["grid"])

    def _apply_centered_legend(self, ax, tc: dict, ncol: int = 2, y_anchor: float = 1.03):
        """Place a clean horizontally centered legend just above the plot area."""
        leg = ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, y_anchor),
            ncol=ncol,
            frameon=True,
            fontsize=8.5,
            facecolor=tc["legend_bg"],
            edgecolor=tc["legend_edge"],
        )
        for t in leg.get_texts():
            t.set_color(tc["text"])
        return leg

    def _sync_period_values(self):
        """Populate combo_period_value cleanly for the active period mode."""
        mode = self.combo_period_mode.currentData() or "all"
        source = self.combo_source.currentData() or "All"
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
            self.combo_period_value.addItem("📊 All Months (Comparison)", "all_months")
            idx = self.combo_period_value.findData(prev_val)
            self.combo_period_value.setCurrentIndex(idx if idx >= 0 else 0)
            self.combo_period_value.show()
        elif mode == "yearly":
            years = self.ledger_service.get_available_years(source=source)
            self.combo_period_value.addItem("📊 All Years (Yearly Breakdown)", "all_years")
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
        self.chk_range.blockSignals(True)
        self.chk_range.setChecked(active)
        self.chk_range.setProperty("activeFilter", active)
        self.chk_range.style().unpolish(self.chk_range)
        self.chk_range.style().polish(self.chk_range)
        self.chk_range.setText("📅 Date Range: Filter Active" if active else "📅 Date Range: All Time")
        self.chk_range.blockSignals(False)
        self.date_from.setEnabled(active)
        self.date_to.setEnabled(active)

    def _sync_period_mode_buttons(self, active_mode: str):
        """Sync the quick-access period mode pills with combo_period_mode."""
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

    def _on_period_mode_changed(self):
        mode = self.combo_period_mode.currentData() or "all"
        self._sync_period_mode_buttons(mode)
        self._sync_period_values()
        self._set_custom_range_ui(mode == "custom")
        self.refresh()

    def _on_source_changed(self):
        mode = self.combo_period_mode.currentData() or "all"
        if mode in ("monthly", "yearly"):
            self._sync_period_values()
        self.refresh()

    def _on_date_changed(self):
        if self.chk_range.isChecked():
            self.refresh()

    def _toggle_date_filter(self):
        active = self.chk_range.isChecked()
        self.combo_period_mode.blockSignals(True)
        target_mode = "custom" if active else "all"
        idx = self.combo_period_mode.findData(target_mode)
        if idx >= 0:
            self.combo_period_mode.setCurrentIndex(idx)
        self.combo_period_mode.blockSignals(False)
        self._sync_period_mode_buttons(target_mode)
        self._sync_period_values()
        self._set_custom_range_ui(active)
        self.refresh()

    def _reset_range(self):
        self.combo_period_mode.blockSignals(True)
        idx = self.combo_period_mode.findData("all")
        if idx >= 0:
            self.combo_period_mode.setCurrentIndex(idx)
        self.combo_period_mode.blockSignals(False)
        self._sync_period_mode_buttons("all")
        self.combo_period_value.hide()
        self._set_custom_range_ui(False)
        self.refresh()

    def _on_filter_changed(self):
        self.refresh()

    def _resolve_active_query_params(self):
        """Return (start_date, end_date, granularity, period_label) from active filter controls."""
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
                    label = datetime(year, month, 1).strftime("%B %Y")
                    return start_d, end_d, "monthly", label
                except (ValueError, TypeError):
                    pass
            return None, None, "monthly", "All Months"

        if mode == "yearly":
            val = self.combo_period_value.currentData()
            if val == "all_years":
                return None, None, "yearly", "All Years (Yearly)"
            if val:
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
                    return start_d, end_d, "monthly", f"Year {year:04d}"
                except (ValueError, TypeError):
                    pass
            return None, None, "yearly", "Yearly"

        if mode == "custom" or self.chk_range.isChecked():
            start_d = self.date_from.date().toString("yyyy-MM-dd")
            end_d = self.date_to.date().toString("yyyy-MM-dd")
            return start_d, end_d, "monthly", f"{start_d} to {end_d}"

        return None, None, "monthly", "All Time"

    def _chart_theme_colors(self):
        is_dark = self.ledger_service.get_settings().theme == "dark"
        if is_dark:
            return {
                "bg": "#1E293B",
                "title": "#F8FAFC",
                "text": "#CBD5E1",
                "grid": "#334155",
                "edge": "#1E293B",
                "legend_bg": "#0F172A",
                "legend_edge": "#475569",
            }
        return {
            "bg": "#FFFFFF",
            "title": "#0F172A",
            "text": "#475569",
            "grid": "#CBD5E1",
            "edge": "#FFFFFF",
            "legend_bg": "#FFFFFF",
            "legend_edge": "#CBD5E1",
        }

    def refresh(self):
        """Fetch analytics data and render the active tab immediately (others lazily)."""
        mode = self.combo_period_mode.currentData() or "all"
        if mode in ("monthly", "yearly") and self.combo_period_value.count() == 0:
            self._sync_period_values()

        start_d, end_d, granularity, period_label = self._resolve_active_query_params()
        source = self.combo_source.currentData() or "All"

        data = self.ledger_service.get_analytics_data(
            start_date=start_d,
            end_date=end_d,
            source=source,
            granularity=granularity,
        )
        self._cached_analytics_data = data
        self.mark_all_tabs_dirty()

        # Update Income & Expenses Stats Cards placed cleanly below the Date Filter
        total_inc = round(sum(data["monthly_incomes"]), 2)
        total_exp = round(sum(data["monthly_expenses"]), 2)
        net_saved = round(total_inc - total_exp, 2)
        src_bd = data.get("source_breakdown", {})
        acc_inc = src_bd.get("Account", {}).get("credits", 0.0)
        cash_inc = src_bd.get("Cash", {}).get("credits", 0.0)
        acc_exp = src_bd.get("Account", {}).get("debits", 0.0)
        cash_exp = src_bd.get("Cash", {}).get("debits", 0.0)
        tx_total = data.get("total_tx_in_range", 0)

        inc_sub = (
            f"Bank: {format_currency(acc_inc)} | Cash: {format_currency(cash_inc)}"
            if source == "All"
            else f"{source} Credits"
        )
        exp_sub = (
            f"Bank: {format_currency(acc_exp)} | Cash: {format_currency(cash_exp)}"
            if source == "All"
            else f"{source} Debits"
        )
        net_sign = "+" if net_saved > 0 else ("-" if net_saved < 0 else "")

        self.card_stat_income.update_card(
            title="Total Income (Credits)",
            value=format_currency(total_inc),
            subtitle=inc_sub,
            theme="credit",
        )
        self.card_stat_expenses.update_card(
            title="Total Expenses (Debits)",
            value=format_currency(total_exp),
            subtitle=exp_sub,
            theme="debit",
        )
        self.card_stat_net.update_card(
            title="Net Savings / Flow",
            value=f"{net_sign}{format_currency(abs(net_saved))}",
            subtitle="Surplus" if net_saved >= 0 else "Deficit",
            theme="credit" if net_saved >= 0 else "debit",
        )
        self.card_stat_volume.update_card(
            title="Transactions Analyzed",
            value=f"{tx_total} Entries",
            subtitle=f"{period_label} • {source}",
            theme="balance",
        )

        split_note = (
            f" (Bank: {format_currency(acc_exp)}, Cash: {format_currency(cash_exp)})"
            if source == "All" and (acc_exp > 0 or cash_exp > 0)
            else ""
        )
        self.lbl_period_stats.setText(
            f"{period_label} [{source}]  —  "
            f"Income: {format_currency(total_inc)}  |  "
            f"Expenses: {format_currency(total_exp)}{split_note}  |  "
            f"Net: {net_sign}{format_currency(abs(net_saved))}"
        )

        self._render_tab(self.tabs.currentIndex())

    def _on_tab_changed(self, tab_index: int):
        if tab_index in self._dirty_tabs:
            self._render_tab(tab_index)

    def _render_tab(self, tab_index: int):
        if self._cached_analytics_data is None:
            return
        data = self._cached_analytics_data
        if tab_index == 0:
            self._plot_income_vs_expense(data)
            self._plot_personal_vs_family(data)
            self._populate_overview_period_table(data)
        elif tab_index == 1:
            self._plot_payment_type_comparison(data)
        elif tab_index == 2:
            self._plot_category_breakdown(data)
        elif tab_index == 3:
            self._plot_balance_trend(data)
        elif tab_index == 4:
            self._plot_monthly_trends(data)
        elif tab_index == 5:
            self._plot_source_comparison(data)
        self._dirty_tabs.discard(tab_index)

    def _populate_overview_period_table(self, data):
        """Populate Tab 1 Period-by-Period breakdown table with totals row."""
        months = data.get("months", [])
        incomes = data.get("monthly_incomes", [])
        expenses = data.get("monthly_expenses", [])
        c_counts = data.get("monthly_credit_counts", [0] * len(months))
        d_counts = data.get("monthly_debit_counts", [0] * len(months))

        rows = []
        for m, inc, c_cnt, exp, d_cnt in zip(months, incomes, c_counts, expenses, d_counts):
            net = round(inc - exp, 2)
            savings_rate = f"{((net / inc) * 100):.1f}%" if inc > 0 else "—"
            rows.append({
                "label": m,
                "credits": inc,
                "credit_count": c_cnt,
                "debits": exp,
                "debit_count": d_cnt,
                "net": net,
                "last_col": savings_rate,
            })

        if len(rows) > 1:
            tot_inc = round(sum(incomes), 2)
            tot_exp = round(sum(expenses), 2)
            tot_net = round(tot_inc - tot_exp, 2)
            tot_rate = f"{((tot_net / tot_inc) * 100):.1f}%" if tot_inc > 0 else "—"
            rows.append({
                "label": "Total / Overall",
                "credits": tot_inc,
                "credit_count": sum(c_counts),
                "debits": tot_exp,
                "debit_count": sum(d_counts),
                "net": tot_net,
                "last_col": tot_rate,
                "is_total": True,
            })

        self._populate_cashflow_table(self.overview_period_table, rows)

    def _plot_income_vs_expense(self, data):
        tc = self._chart_theme_colors()
        fig = self.canvas_income_expense.fig
        fig.clear()
        fig.set_facecolor(tc["bg"])
        ax = fig.add_subplot(111)

        months = data["months"]
        incomes = data["monthly_incomes"]
        expenses = data["monthly_expenses"]

        if not months:
            ax.set_facecolor(tc["bg"])
            ax.text(
                0.5, 0.5, "No transaction records for selected range.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax.axis("off")
            self.canvas_income_expense.draw()
            return

        x = np.arange(len(months))
        width = 0.35

        bars_inc = ax.bar(x - width / 2, incomes, width, label="Income (Credits)", color="#16A34A", alpha=0.92)
        bars_exp = ax.bar(x + width / 2, expenses, width, label="Expenses (Debits)", color="#DC2626", alpha=0.92)

        title_prefix = "Yearly" if data.get("granularity") == "yearly" else "Monthly"
        self._style_axis(ax, tc, f"{title_prefix} Income vs Expenses", title_size=11)
        ax.set_xticks(x)
        ax.set_xticklabels(months, rotation=28, ha="right", fontsize=8.5, color=tc["text"])

        max_val = max(incomes + expenses + [1.0])
        ax.set_ylim(0, max_val * 1.24)
        if len(months) <= 10:
            for bar in list(bars_inc) + list(bars_exp):
                h = bar.get_height()
                if h > 0:
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        h + max_val * 0.02,
                        f"₹{h:,.0f}",
                        ha="center",
                        va="bottom",
                        fontsize=7.5,
                        fontweight="bold",
                        color=tc["text"],
                    )

        self._apply_centered_legend(ax, tc, ncol=2)

        fig.tight_layout(pad=1.4)
        self.canvas_income_expense.draw()

    def _plot_personal_vs_family(self, data):
        tc = self._chart_theme_colors()
        fig = self.canvas_personal_family.fig
        fig.clear()
        fig.set_facecolor(tc["bg"])
        ax = fig.add_subplot(111)
        ax.set_facecolor(tc["bg"])

        p_exp = data["personal_expenses"]
        f_exp = data["family_expenses"]
        g_exp = data.get("grandparents_expenses", 0.0)

        slices = [
            ("Personal", p_exp, "#6366F1"),
            ("Family", f_exp, "#F59E0B"),
            ("Grandparent's\nFamily", g_exp, "#10B981"),
        ]
        non_zero = [(lbl, val, col) for lbl, val, col in slices if val > 0]

        if not non_zero:
            ax.text(
                0.5, 0.5, "No expense data to display.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax.axis("off")
            self.canvas_personal_family.draw()
            return

        values = [item[1] for item in non_zero]
        labels = [f"{item[0]}\n{format_currency(item[1])}" for item in non_zero]
        colors_pie = [item[2] for item in non_zero]

        wedges, texts, autotexts = ax.pie(
            values,
            labels=labels,
            autopct="%1.1f%%",
            startangle=140,
            colors=colors_pie,
            wedgeprops=dict(width=0.42, edgecolor=tc["edge"], linewidth=2),
            pctdistance=0.76,
        )

        for autotext in autotexts:
            autotext.set_color("white")
            autotext.set_weight("bold")
            autotext.set_fontsize(9.5)

        for text in texts:
            text.set_color(tc["text"])
            text.set_fontsize(8.5)

        total_exp = sum(values)
        ax.set_aspect("equal")
        ax.text(
            0, 0, f"Total\n{format_currency(total_exp)}",
            ha="center", va="center", fontsize=9, fontweight="bold", color=tc["title"],
        )
        ax.set_title("Type of Payment Split", fontsize=11, fontweight="bold", color=tc["title"], pad=12)
        fig.tight_layout(pad=1.4)
        self.canvas_personal_family.draw()

    def _plot_payment_type_comparison(self, data):
        """Plot grouped Credits vs Debits and Net Cash Flow for each Type of Payment."""
        tc = self._chart_theme_colors()
        breakdown = data.get("payment_type_breakdown", {})
        pay_types = list(breakdown.keys())
        credits_vals = [breakdown[pt]["credits"] for pt in pay_types]
        debits_vals = [breakdown[pt]["debits"] for pt in pay_types]
        net_vals = [breakdown[pt]["net"] for pt in pay_types]

        has_data = any(c > 0 or d > 0 for c, d in zip(credits_vals, debits_vals))

        # 1. Grouped Credits vs Debits Bar Chart
        fig1 = self.canvas_payment_credits_debits.fig
        fig1.clear()
        fig1.set_facecolor(tc["bg"])
        ax1 = fig1.add_subplot(111)

        if not has_data:
            ax1.set_facecolor(tc["bg"])
            ax1.text(
                0.5, 0.5, "No transactions in selected range.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax1.axis("off")
            self.canvas_payment_credits_debits.draw()
        else:
            x = np.arange(len(pay_types))
            width = 0.28
            gap = 0.03
            bars_c = ax1.bar(x - width / 2 - gap, credits_vals, width, label="Credits (Income)", color="#16A34A", alpha=0.92)
            bars_d = ax1.bar(x + width / 2 + gap, debits_vals, width, label="Debits (Expenses)", color="#DC2626", alpha=0.92)

            self._style_axis(ax1, tc, "Credits vs Debits by Type of Payment", title_size=11)
            ax1.set_xticks(x)
            display_x_labels = [pt.replace("Grandparent's ", "Grandparent's\n") for pt in pay_types]
            ax1.set_xticklabels(display_x_labels, fontsize=9, fontweight="bold", color=tc["text"])

            max_val = max(credits_vals + debits_vals + [1.0])
            ax1.set_ylim(0, max_val * 1.24)
            for bar in list(bars_c) + list(bars_d):
                h = bar.get_height()
                if h > 0:
                    ax1.text(
                        bar.get_x() + bar.get_width() / 2,
                        h + max_val * 0.02,
                        f"₹{h:,.0f}",
                        ha="center",
                        va="bottom",
                        fontsize=8,
                        fontweight="bold",
                        color=tc["text"],
                    )

            self._apply_centered_legend(ax1, tc, ncol=2)
            fig1.tight_layout(pad=1.4)
            self.canvas_payment_credits_debits.draw()

        # 2. Net Cash Flow by Payment Type
        fig2 = self.canvas_payment_net.fig
        fig2.clear()
        fig2.set_facecolor(tc["bg"])
        ax2 = fig2.add_subplot(111)
        ax2.set_facecolor(tc["bg"])

        if not has_data:
            ax2.text(
                0.5, 0.5, "No net flow data.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax2.axis("off")
            self.canvas_payment_net.draw()
        else:
            from matplotlib.ticker import MaxNLocator
            y_pos = np.arange(len(pay_types))[::-1]
            bar_colors = ["#16A34A" if v >= 0 else "#DC2626" for v in net_vals]
            bars_n = ax2.barh(y_pos, net_vals, color=bar_colors, alpha=0.9, height=0.45)
            ax2.axvline(0, color=tc["grid"], linewidth=1.2)
            ax2.set_yticks(y_pos)
            display_y_labels = [pt.replace("Grandparent's ", "Grandparent's\n") for pt in pay_types]
            ax2.set_yticklabels(display_y_labels, fontsize=9, fontweight="bold", color=tc["text"])
            ax2.tick_params(axis="x", colors=tc["text"], labelsize=8)
            ax2.xaxis.set_major_locator(MaxNLocator(4))
            ax2.xaxis.grid(True, linestyle="--", alpha=0.4, color=tc["grid"])
            ax2.set_axisbelow(True)
            ax2.xaxis.set_major_formatter(lambda val, pos: f"₹{val:,.0f}")
            ax2.set_title("Net Cash Flow (Credits − Debits)", fontsize=11, fontweight="bold", color=tc["title"], pad=10)
            ax2.spines["top"].set_visible(False)
            ax2.spines["right"].set_visible(False)
            ax2.spines["left"].set_color(tc["grid"])
            ax2.spines["bottom"].set_color(tc["grid"])

            max_abs = max([abs(v) for v in net_vals] + [1.0])
            ax2.set_xlim(-max_abs * 1.45, max_abs * 1.45)
            for bar, val in zip(bars_n, net_vals):
                offset = max_abs * 0.04 * (1 if val >= 0 else -1)
                ha = "left" if val >= 0 else "right"
                prefix = "+" if val > 0 else ""
                ax2.text(
                    val + offset,
                    bar.get_y() + bar.get_height() / 2,
                    f"{prefix}₹{val:,.0f}",
                    va="center",
                    ha=ha,
                    fontsize=8,
                    fontweight="bold",
                    color="#16A34A" if val >= 0 else "#DC2626",
                )

            fig2.subplots_adjust(left=0.31, right=0.94, top=0.85, bottom=0.16)
            self.canvas_payment_net.draw()

        # 3. Populate summary table below charts (exact 3 rows matching PAYMENT_TYPES)
        total_debits_all = sum(debits_vals)
        rows = []
        for pt in pay_types:
            st = breakdown[pt]
            share_pct = (st["debits"] / total_debits_all * 100) if total_debits_all > 0 else 0.0
            rows.append({
                "label": pt,
                "credits": st["credits"],
                "credit_count": st["credit_count"],
                "debits": st["debits"],
                "debit_count": st["debit_count"],
                "net": st["net"],
                "last_col": f"{share_pct:.1f}%",
            })
        self._populate_cashflow_table(self.payment_breakdown_table, rows)

    def _plot_category_breakdown(self, data):
        tc = self._chart_theme_colors()
        fig = self.canvas_categories.fig
        fig.clear()
        fig.set_facecolor(tc["bg"])
        ax = fig.add_subplot(111)
        ax.set_facecolor(tc["bg"])

        cat_exp = data.get("category_expenses", {})
        cat_details = data.get("category_details", [])
        if not cat_exp:
            ax.text(
                0.5, 0.5, "No category expense data available for selected range.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax.axis("off")
            self.canvas_categories.draw()
            self.category_breakdown_table.setRowCount(0)
            return

        categories = list(cat_exp.keys())[::-1]
        amounts = list(cat_exp.values())[::-1]
        total_amt = sum(amounts) or 1.0
        palette = [
            "#3B82F6", "#6366F1", "#10B981", "#F59E0B",
            "#EC4899", "#8B5CF6", "#14B8A6", "#EF4444",
        ]
        bar_colors = [palette[i % len(palette)] for i in range(len(categories))]

        y_pos = np.arange(len(categories))
        bars = ax.barh(y_pos, amounts, color=bar_colors, alpha=0.92, height=0.6)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(categories, fontsize=9.5, color=tc["text"], fontweight="bold")
        ax.tick_params(axis="x", colors=tc["text"], labelsize=8.5)
        ax.xaxis.grid(True, linestyle="--", alpha=0.4, color=tc["grid"])
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(lambda val, pos: f"₹{val:,.0f}")
        ax.set_title("Expenses by Real-Life Category", fontsize=11, fontweight="bold", color=tc["title"], pad=10)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(tc["grid"])
        ax.spines["bottom"].set_color(tc["grid"])

        max_amt = max(amounts) if amounts else 1.0
        ax.set_xlim(0, max_amt * 1.28)
        for bar, amt in zip(bars, amounts):
            share_pct = amt / total_amt * 100.0
            ax.text(
                bar.get_width() + max_amt * 0.015,
                bar.get_y() + bar.get_height() / 2,
                f"{format_currency(amt)} ({share_pct:.1f}%)",
                va="center",
                ha="left",
                fontsize=8.5,
                fontweight="bold",
                color=tc["text"],
            )

        fig.tight_layout()
        self.canvas_categories.draw()

        # Populate side-by-side Category Expense Ledger Table
        details = cat_details or [
            {
                "category": cat,
                "amount": amt,
                "count": 0,
                "share_pct": round(amt / total_amt * 100.0, 2),
            }
            for cat, amt in cat_exp.items()
        ]
        self.category_breakdown_table.setRowCount(len(details))
        for r_idx, row in enumerate(details):
            cnt = row["count"]
            avg_txn = round(row["amount"] / cnt, 2) if cnt > 0 else row["amount"]
            self.category_breakdown_table.setItem(r_idx, 0, self._make_item(row["category"], bold=True))
            self.category_breakdown_table.setItem(
                r_idx, 1, self._make_item(format_currency(row["amount"]), Qt.AlignRight | Qt.AlignVCenter, bold=True, color="#DC2626"),
            )
            self.category_breakdown_table.setItem(r_idx, 2, self._make_item(str(cnt), Qt.AlignCenter))
            self.category_breakdown_table.setItem(r_idx, 3, self._make_item(f"{row['share_pct']:.1f}%", Qt.AlignCenter, bold=True))
            self.category_breakdown_table.setItem(
                r_idx, 4, self._make_item(format_currency(avg_txn), Qt.AlignRight | Qt.AlignVCenter),
            )

    def _plot_balance_trend(self, data):
        tc = self._chart_theme_colors()
        bsum = data.get("balance_summary", {})
        start_bal = bsum.get("start", 0.0)
        end_bal = bsum.get("end", 0.0)
        peak_bal = bsum.get("max", 0.0)
        low_bal = bsum.get("min", 0.0)
        net_delta = round(end_bal - start_bal, 2)
        delta_sign = "+" if net_delta > 0 else ("-" if net_delta < 0 else "")

        self.card_bal_start.update_card(
            "Starting Balance", format_currency(start_bal),
            bsum.get("start_date") or "Opening period", theme="balance",
        )
        self.card_bal_peak.update_card(
            "Peak Balance", format_currency(peak_bal),
            bsum.get("max_date") or "Highest recorded", theme="credit",
        )
        self.card_bal_low.update_card(
            "Lowest Balance", format_currency(low_bal),
            bsum.get("min_date") or "Minimum recorded", theme="debit",
        )
        self.card_bal_end.update_card(
            "Ending Balance", format_currency(end_bal),
            f"Net {delta_sign}{format_currency(abs(net_delta))} ({bsum.get('end_date') or 'Closing'})",
            theme="credit" if net_delta >= 0 else "debit",
        )

        fig = self.canvas_balance_trend.fig
        fig.clear()
        fig.set_facecolor(tc["bg"])
        ax = fig.add_subplot(111)

        points = data["balance_trend"]
        if not points:
            ax.set_facecolor(tc["bg"])
            ax.text(
                0.5, 0.5, "No balance trend points available.",
                ha="center", va="center", color="#94A3B8", fontsize=11,
            )
            ax.axis("off")
            self.canvas_balance_trend.draw()
            return

        dates = [p[0] for p in points]
        balances = [p[1] for p in points]
        x = list(range(len(dates)))

        ax.plot(x, balances, color="#2563EB", linewidth=2.2, marker="o", markersize=3.5, label="Net Balance (₹)")
        ax.fill_between(x, balances, min(balances) if min(balances) < 0 else 0, color="#93C5FD", alpha=0.22)
        ax.axhline(start_bal, color="#64748B", linestyle=":", linewidth=1.2, label=f"Opening ({format_currency(start_bal)})")

        peak_idx = max(range(len(balances)), key=lambda i: balances[i])
        low_idx = min(range(len(balances)), key=lambda i: balances[i])
        ax.scatter([peak_idx], [balances[peak_idx]], color="#16A34A", s=55, zorder=5, label=f"Peak ({format_currency(balances[peak_idx])})")
        ax.scatter([low_idx], [balances[low_idx]], color="#DC2626", s=55, zorder=5, label=f"Low ({format_currency(balances[low_idx])})")

        self._style_axis(ax, tc, "Running Net Balance Trajectory", title_size=11)

        step = max(1, len(dates) // 10)
        tick_indices = list(range(0, len(dates), step))
        if len(dates) - 1 not in tick_indices:
            tick_indices.append(len(dates) - 1)

        ax.set_xticks(tick_indices)
        ax.set_xticklabels([dates[i] for i in tick_indices], rotation=28, ha="right", fontsize=8.5, color=tc["text"])
        self._apply_centered_legend(ax, tc, ncol=4)

        fig.tight_layout(pad=1.4)
        self.canvas_balance_trend.draw()

    def _plot_monthly_trends(self, data):
        tc = self._chart_theme_colors()
        months = data["months"]
        expenses = data["monthly_expenses"]
        credits = data["monthly_incomes"]
        gran_label = "Yearly" if data.get("granularity") == "yearly" else "Monthly"

        # Update top summary cards for Expense & Credit Trends
        if months:
            avg_exp = round(sum(expenses) / len(expenses), 2)
            avg_inc = round(sum(credits) / len(credits), 2)
            pk_exp_idx = max(range(len(expenses)), key=lambda i: expenses[i])
            pk_inc_idx = max(range(len(credits)), key=lambda i: credits[i])
            self.card_trend_avg_exp.update_card("Avg Expense / Period", format_currency(avg_exp), f"Across {len(months)} period(s)", theme="debit")
            self.card_trend_peak_exp.update_card("Peak Expense Period", format_currency(expenses[pk_exp_idx]), months[pk_exp_idx], theme="debit")
            self.card_trend_avg_inc.update_card("Avg Income / Period", format_currency(avg_inc), f"Across {len(months)} period(s)", theme="credit")
            self.card_trend_peak_inc.update_card("Peak Income Period", format_currency(credits[pk_inc_idx]), months[pk_inc_idx], theme="credit")
        else:
            avg_exp = 0.0
            avg_inc = 0.0
            self.card_trend_avg_exp.update_card("Avg Expense / Period", "₹0.00", "No periods", theme="debit")
            self.card_trend_peak_exp.update_card("Peak Expense Period", "₹0.00", "No periods", theme="debit")
            self.card_trend_avg_inc.update_card("Avg Income / Period", "₹0.00", "No periods", theme="credit")
            self.card_trend_peak_inc.update_card("Peak Income Period", "₹0.00", "No periods", theme="credit")

        trend_specs = [
            (self.canvas_expense_trend, expenses, "#DC2626", "#FCA5A5", "s", f"{gran_label} Expense Trend", "No expense trends available.", avg_exp),
            (self.canvas_credit_trend, credits, "#16A34A", "#86EFAC", "^", f"{gran_label} Credit Trend", "No credit trends available.", avg_inc),
        ]
        for canvas, series, line_col, fill_col, marker, title, empty_msg, avg_val in trend_specs:
            fig = canvas.fig
            fig.clear()
            fig.set_facecolor(tc["bg"])
            ax = fig.add_subplot(111)

            if not months:
                ax.set_facecolor(tc["bg"])
                ax.text(0.5, 0.5, empty_msg, ha="center", va="center", color="#94A3B8")
                ax.axis("off")
                canvas.draw()
                continue

            x = list(range(len(months)))
            ax.plot(x, series, color=line_col, linewidth=2.4, marker=marker, markersize=5.5, label=title)
            ax.fill_between(x, series, 0, color=fill_col, alpha=0.25)
            ax.axhline(avg_val, color=line_col, linestyle="--", linewidth=1.1, alpha=0.65, label=f"Avg: {format_currency(avg_val)}")
            self._style_axis(ax, tc, title, title_size=11)
            ax.set_xticks(x)
            ax.set_xticklabels(months, rotation=28, ha="right", fontsize=8.5, color=tc["text"])

            max_s = max(series + [1.0])
            ax.set_ylim(0, max_s * 1.24)
            if len(months) <= 10:
                for xi, val in zip(x, series):
                    if val > 0:
                        ax.text(
                            xi, val + max_s * 0.03, f"₹{val:,.0f}",
                            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=tc["text"],
                        )

            self._apply_centered_legend(ax, tc, ncol=2)
            fig.tight_layout(pad=1.4)
            canvas.draw()

    def _plot_source_comparison(self, data):
        tc = self._chart_theme_colors()
        src_breakdown = data.get("source_breakdown", {})
        display_names = ["Bank Account", "Cash Wallet"]
        acc_st = src_breakdown.get("Account", {"credits": 0.0, "debits": 0.0, "credit_count": 0, "debit_count": 0, "net": 0.0})
        cash_st = src_breakdown.get("Cash", {"credits": 0.0, "debits": 0.0, "credit_count": 0, "debit_count": 0, "net": 0.0})
        stats_list = [acc_st, cash_st]

        # 1. Grouped Bar Chart: Account vs Cash Expenses
        fig1 = self.canvas_source_bars.fig
        fig1.clear()
        fig1.set_facecolor(tc["bg"])
        ax1 = fig1.add_subplot(111)

        months = data.get("months", [])
        acc_m = data.get("monthly_account_expenses", [])
        cash_m = data.get("monthly_cash_expenses", [])

        if not months or (sum(acc_m) <= 0 and sum(cash_m) <= 0):
            ax1.set_facecolor(tc["bg"])
            ax1.text(0.5, 0.5, "No Account or Cash expense data for selected range.", ha="center", va="center", color="#94A3B8", fontsize=11)
            ax1.axis("off")
            self.canvas_source_bars.draw()
        else:
            x = np.arange(len(months))
            width = 0.36
            gran_label = "Yearly" if data.get("granularity") == "yearly" else "Monthly"
            bars_a = ax1.bar(x - width / 2, acc_m, width, label="Bank Account Expenses", color="#2563EB", alpha=0.92)
            bars_c = ax1.bar(x + width / 2, cash_m, width, label="Cash Wallet Expenses", color="#F59E0B", alpha=0.92)
            self._style_axis(ax1, tc, f"{gran_label} Expenses: Bank Account vs Cash", title_size=11)
            ax1.set_xticks(x)
            ax1.set_xticklabels(months, rotation=25, ha="right", fontsize=8.5, color=tc["text"])

            max_val = max(acc_m + cash_m + [1.0])
            ax1.set_ylim(0, max_val * 1.24)
            if len(months) <= 10:
                for bar in list(bars_a) + list(bars_c):
                    h = bar.get_height()
                    if h > 0:
                        ax1.text(
                            bar.get_x() + bar.get_width() / 2,
                            h + max_val * 0.02,
                            f"₹{h:,.0f}",
                            ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=tc["text"],
                        )

            self._apply_centered_legend(ax1, tc, ncol=2)
            fig1.tight_layout(pad=1.4)
            self.canvas_source_bars.draw()

        # 2. Donut Chart: Account vs Cash Expense Split
        fig2 = self.canvas_source_donut.fig
        fig2.clear()
        fig2.set_facecolor(tc["bg"])
        ax2 = fig2.add_subplot(111)
        ax2.set_facecolor(tc["bg"])

        exp_vals = [acc_st["debits"], cash_st["debits"]]
        if sum(exp_vals) <= 0:
            ax2.text(0.5, 0.5, "No Expense Share Data.", ha="center", va="center", color="#94A3B8", fontsize=11)
            ax2.axis("off")
            self.canvas_source_donut.draw()
        else:
            slices = [
                (lbl, val, col)
                for lbl, val, col in [("Bank Account", acc_st["debits"], "#2563EB"), ("Cash Wallet", cash_st["debits"], "#F59E0B")]
                if val > 0
            ]
            wedges, texts, autotexts = ax2.pie(
                [s[1] for s in slices],
                labels=[f"{s[0]}\n{format_currency(s[1])}" for s in slices],
                colors=[s[2] for s in slices],
                autopct="%1.1f%%",
                startangle=140,
                pctdistance=0.78,
                wedgeprops={"width": 0.45, "edgecolor": tc["edge"], "linewidth": 2},
                textprops={"fontsize": 8.5, "color": tc["text"]},
            )
            for at in autotexts:
                at.set_color("white")
                at.set_fontweight("bold")
            ax2.set_aspect("equal")
            ax2.text(
                0, 0, f"Total\n{format_currency(sum(exp_vals))}",
                ha="center", va="center", fontsize=9, fontweight="bold", color=tc["title"],
            )
            ax2.set_title("Expense Share: Account vs Cash", fontsize=11, fontweight="bold", color=tc["title"], pad=12)
            fig2.tight_layout(pad=1.4)
            self.canvas_source_donut.draw()

        # 3. Breakdown Table (exact 2 rows: Bank Account, Cash Wallet)
        total_exp_all = sum(s["debits"] for s in stats_list)
        rows = []
        for label, st in zip(display_names, stats_list):
            share = (st["debits"] / total_exp_all * 100) if total_exp_all > 0 else 0.0
            rows.append({
                "label": label,
                "credits": st["credits"],
                "credit_count": st["credit_count"],
                "debits": st["debits"],
                "debit_count": st["debit_count"],
                "net": st.get("net", st["credits"] - st["debits"]),
                "last_col": f"{share:.1f}%",
            })
        self._populate_cashflow_table(self.source_breakdown_table, rows)

