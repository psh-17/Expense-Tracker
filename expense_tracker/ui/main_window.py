"""
Main Window containing sidebar navigation, stacked views,
status bar, theme switching, and global keyboard shortcuts.
"""

from typing import Dict

from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.config import APP_NAME, APP_VERSION, SOURCE_CASH
from expense_tracker.services.export_service import ExportService
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.formatters import format_currency
from expense_tracker.ui.styles import get_dark_theme, get_light_theme
from expense_tracker.ui.views.add_transaction_view import AddTransactionView
from expense_tracker.ui.views.analytics_view import AnalyticsView
from expense_tracker.ui.views.calendar_view import CalendarView
from expense_tracker.ui.views.cash_view import CashView
from expense_tracker.ui.views.dashboard_view import DashboardView
from expense_tracker.ui.views.settings_view import SettingsView
from expense_tracker.ui.views.transactions_view import TransactionsView
from expense_tracker.utils.icon_generator import apply_win32_window_icons, build_app_qicon


class MainWindow(QMainWindow):
    """
    Primary desktop application window with sidebar navigation,
    view switching, theme management, and status bar.
    """

    def __init__(self, ledger_service: LedgerService):
        super().__init__()
        self.ledger_service = ledger_service
        self._win32_icon_applied = False
        self.setWindowTitle(APP_NAME)
        self.resize(1200, 800)
        self.setMinimumSize(1000, 680)

        self._setup_app_icon()
        self._init_ui()
        self._setup_shortcuts()
        self._apply_theme()
        self.refresh_all_views()

    def _setup_app_icon(self):
        icon = build_app_qicon()
        if not icon.isNull():
            self.setWindowIcon(icon)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._win32_icon_applied:
            self._win32_icon_applied = True
            hwnd = int(self.winId())
            apply_win32_window_icons(hwnd)
            QTimer.singleShot(0, lambda h=hwnd: apply_win32_window_icons(h))

    def _init_ui(self):
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Sidebar Container
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(230)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(12, 20, 12, 20)
        sidebar_layout.setSpacing(6)

        # Brand Header
        brand_layout = QVBoxLayout()
        brand_layout.setSpacing(2)

        app_title = QLabel("Expense Tracker")
        app_title.setObjectName("appTitle")
        app_subtitle = QLabel("Personal & Family")
        app_subtitle.setObjectName("appSubtitle")

        brand_layout.addWidget(app_title)
        brand_layout.addWidget(app_subtitle)
        sidebar_layout.addLayout(brand_layout)

        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setStyleSheet("color: #1E293B; margin-bottom: 10px;")
        sidebar_layout.addWidget(div)

        # Navigation Buttons Group
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.btn_nav_dashboard = self._create_nav_button("📊  Dashboard", 0)
        self.btn_nav_calendar = self._create_nav_button("📅  Calendar", 1)
        self.btn_nav_transactions = self._create_nav_button("📋  Transactions", 2)
        self.btn_nav_cash = self._create_nav_button("💵  Cash Wallet", 6)
        self.btn_nav_add_tx = self._create_nav_button("➕  Add Transaction", 3)
        self.btn_nav_analytics = self._create_nav_button("📈  Analytics", 4)
        self.btn_nav_settings = self._create_nav_button("⚙️  Settings", 5)

        sidebar_layout.addWidget(self.btn_nav_dashboard)
        sidebar_layout.addWidget(self.btn_nav_calendar)
        sidebar_layout.addWidget(self.btn_nav_transactions)
        sidebar_layout.addWidget(self.btn_nav_cash)
        sidebar_layout.addWidget(self.btn_nav_add_tx)
        sidebar_layout.addWidget(self.btn_nav_analytics)
        sidebar_layout.addWidget(self.btn_nav_settings)

        sidebar_layout.addStretch()

        # Quick Balance Pill in Sidebar
        self.sidebar_balance_frame = QFrame()
        self.sidebar_balance_frame.setStyleSheet(
            "background-color: #1E293B; border-radius: 8px; padding: 10px;"
        )
        sb_layout = QVBoxLayout(self.sidebar_balance_frame)
        sb_layout.setContentsMargins(8, 8, 8, 8)
        sb_layout.setSpacing(2)

        lbl_cur_bal = QLabel("ACCOUNT BALANCE")
        lbl_cur_bal.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: 700;")
        self.lbl_sidebar_net = QLabel("₹0.00")
        self.lbl_sidebar_net.setStyleSheet("font-size: 15px; color: #60A5FA; font-weight: 800;")

        lbl_cash_bal = QLabel("CASH IN HAND")
        lbl_cash_bal.setStyleSheet("font-size: 10px; color: #94A3B8; font-weight: 700; margin-top: 6px;")
        self.lbl_sidebar_cash = QLabel("₹0.00")
        self.lbl_sidebar_cash.setStyleSheet("font-size: 14px; color: #FBBF24; font-weight: 800;")

        sb_layout.addWidget(lbl_cur_bal)
        sb_layout.addWidget(self.lbl_sidebar_net)
        sb_layout.addWidget(lbl_cash_bal)
        sb_layout.addWidget(self.lbl_sidebar_cash)
        sidebar_layout.addWidget(self.sidebar_balance_frame)

        # Version tag
        lbl_ver = QLabel(f"v{APP_VERSION} Offline")
        lbl_ver.setStyleSheet("color: #64748B; font-size: 10px; padding-left: 6px; margin-top: 6px;")
        sidebar_layout.addWidget(lbl_ver)

        root_layout.addWidget(self.sidebar)

        # 2. Main Content Stack
        self.stack = QStackedWidget()

        self.view_dashboard = DashboardView(self.ledger_service)
        self.view_calendar = CalendarView(self.ledger_service)
        self.view_transactions = TransactionsView(self.ledger_service)
        self.view_add_tx = AddTransactionView(self.ledger_service)
        self.view_analytics = AnalyticsView(self.ledger_service)
        self.view_settings = SettingsView(self.ledger_service)
        self.view_cash = CashView(self.ledger_service)

        self.stack.addWidget(self.view_dashboard)       # index 0
        self.stack.addWidget(self.view_calendar)        # index 1
        self.stack.addWidget(self.view_transactions)    # index 2
        self.stack.addWidget(self.view_add_tx)          # index 3
        self.stack.addWidget(self.view_analytics)       # index 4
        self.stack.addWidget(self.view_settings)        # index 5
        self.stack.addWidget(self.view_cash)            # index 6

        root_layout.addWidget(self.stack, stretch=1)

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_msg = QLabel("Ready")
        self.status_bar.addWidget(self.status_msg)
        self.status_db_info = QLabel(f"Database: {self.ledger_service.db.db_path.name}")
        self.status_bar.addPermanentWidget(self.status_db_info)

        # Connect inter-view signals
        self.view_dashboard.navigate_to.connect(self.navigate_by_name)
        self.view_dashboard.data_changed.connect(self.refresh_all_views)
        self.view_calendar.navigate_to.connect(self.navigate_by_name)
        self.view_calendar.add_transaction_for_date.connect(self._on_add_for_date)
        self.view_calendar.data_changed.connect(self.refresh_all_views)
        self.view_add_tx.navigate_to.connect(self.navigate_by_name)
        self.view_add_tx.transaction_saved.connect(self._on_transaction_saved)
        self.view_add_tx.categories_changed.connect(self._on_categories_changed)
        self.view_transactions.edit_transaction_requested.connect(self._on_edit_transaction)
        self.view_transactions.data_changed.connect(self.refresh_all_views)
        self.view_cash.data_changed.connect(self.refresh_all_views)
        self.view_cash.categories_changed.connect(self._on_categories_changed)
        self.view_settings.theme_changed.connect(self._on_theme_changed)
        self.view_settings.data_changed.connect(self.refresh_all_views)
        self.view_settings.categories_changed.connect(self._on_categories_changed)

        # Default selection: Dashboard
        self.btn_nav_dashboard.setChecked(True)

    def _create_nav_button(self, label: str, index: int) -> QPushButton:
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setProperty("class", "nav-button")
        btn.clicked.connect(lambda: self._switch_view(index))
        self.nav_group.addButton(btn, index)
        return btn

    def _switch_view(self, index: int):
        self.stack.setCurrentIndex(index)
        button = self.nav_group.button(index)
        if button:
            button.setChecked(True)

        # Refresh the active view
        current_widget = self.stack.currentWidget()
        if hasattr(current_widget, "refresh"):
            current_widget.refresh()

        self._update_sidebar_balance()

    def navigate_by_name(self, name: str):
        mapping = {
            "dashboard": 0,
            "calendar": 1,
            "transactions": 2,
            "add_tx": 3,
            "analytics": 4,
            "settings": 5,
            "cash": 6,
        }
        idx = mapping.get(name, 0)
        self._switch_view(idx)

    def _on_add_for_date(self, date_str: str):
        """Pre-fills the date (and source if Calendar is filtered to Cash) in Add Transaction view."""
        from PySide6.QtCore import QDate
        selected_cal_source = None
        if hasattr(self.view_calendar, "combo_source"):
            cal_src = self.view_calendar.combo_source.currentData()
            if cal_src in ("Account", "Cash"):
                selected_cal_source = cal_src
        self.view_add_tx.reset_form(source=selected_cal_source)
        qdate = QDate.fromString(date_str, "yyyy-MM-dd")
        if qdate.isValid():
            self.view_add_tx.date_edit.setDate(qdate)
        self._switch_view(3)  # Add transaction view

    def _on_transaction_saved(self, tx_id: int):
        self.refresh_all_views()
        self.status_msg.setText(f"Transaction #{tx_id} recorded successfully.")

    def _on_categories_changed(self):
        current = self.stack.currentWidget()
        for view in (self.view_transactions, self.view_add_tx, self.view_cash, self.view_settings):
            if view is not current:
                view.refresh()
        self.refresh_all_views()
        self.status_msg.setText("Categories updated.")

    def _on_edit_transaction(self, tx_id: int):
        self.view_add_tx.load_transaction(tx_id)
        self._switch_view(3)  # Add/Edit view

    def _on_theme_changed(self, theme: str):
        self._apply_theme()
        # Theme-sensitive views (calendar/analytics) re-render on _switch_view; refresh immediately only if visible
        current = self.stack.currentWidget()
        if current is self.view_calendar:
            self.view_calendar.refresh()
        elif current is self.view_analytics:
            self.view_analytics.refresh()
        else:
            self.view_analytics.mark_all_tabs_dirty()

    def _apply_theme(self):
        settings = self.ledger_service.get_settings()
        is_dark = settings.theme == "dark"
        stylesheet = get_dark_theme() if is_dark else get_light_theme()

        palette = self._build_theme_palette(is_dark)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(palette)
            app.setStyleSheet(stylesheet)
        self.setPalette(palette)
        self.setStyleSheet(stylesheet)

        # Ensure every QComboBox popup view inherits the updated palette cleanly
        for combo in self.findChildren(QComboBox):
            if combo.view() is not None:
                combo.view().setPalette(palette)

    @staticmethod
    def _build_theme_palette(is_dark: bool) -> QPalette:
        palette = QPalette()
        if is_dark:
            bg = QColor("#0F172A")
            base = QColor("#1E293B")
            alt_base = QColor("#162032")
            text = QColor("#F8FAFC")
            sub_text = QColor("#94A3B8")
            highlight = QColor("#2563EB")
            highlight_text = QColor("#FFFFFF")
            border = QColor("#475569")
        else:
            bg = QColor("#F8FAFC")
            base = QColor("#FFFFFF")
            alt_base = QColor("#F8FAFC")
            text = QColor("#0F172A")
            sub_text = QColor("#64748B")
            highlight = QColor("#DBEAFE")
            highlight_text = QColor("#1E40AF")
            border = QColor("#CBD5E1")

        palette.setColor(QPalette.Window, bg)
        palette.setColor(QPalette.WindowText, text)
        palette.setColor(QPalette.Base, base)
        palette.setColor(QPalette.AlternateBase, alt_base)
        palette.setColor(QPalette.Text, text)
        palette.setColor(QPalette.Button, base)
        palette.setColor(QPalette.ButtonText, text)
        palette.setColor(QPalette.Highlight, highlight)
        palette.setColor(QPalette.HighlightedText, highlight_text)
        palette.setColor(QPalette.PlaceholderText, sub_text)
        palette.setColor(QPalette.Mid, border)
        return palette

    def refresh_all_views(self):
        """Refreshes active view data and sidebar summary."""
        self._update_sidebar_balance()
        current_widget = self.stack.currentWidget()
        if hasattr(current_widget, "refresh"):
            current_widget.refresh()

    def _update_sidebar_balance(self):
        _, current_bal = self.ledger_service.calculate_ledger()
        _, cash_bal = self.ledger_service.calculate_ledger(source=SOURCE_CASH)
        self.lbl_sidebar_net.setText(format_currency(current_bal))
        if current_bal >= 0:
            self.lbl_sidebar_net.setStyleSheet("font-size: 15px; color: #4ADE80; font-weight: 800;")
        else:
            self.lbl_sidebar_net.setStyleSheet("font-size: 15px; color: #F87171; font-weight: 800;")
        self.lbl_sidebar_cash.setText(format_currency(cash_bal))
        if cash_bal >= 0:
            self.lbl_sidebar_cash.setStyleSheet("font-size: 14px; color: #FBBF24; font-weight: 800;")
        else:
            self.lbl_sidebar_cash.setStyleSheet("font-size: 14px; color: #F87171; font-weight: 800;")

    def _setup_shortcuts(self):
        """Configure keyboard shortcuts for common desktop operations."""
        # Ctrl+D: Dashboard (index 0)
        act_dash = QAction(self)
        act_dash.setShortcut(QKeySequence("Ctrl+D"))
        act_dash.triggered.connect(lambda: self._switch_view(0))
        self.addAction(act_dash)

        # Ctrl+M: Calendar (index 1)
        act_cal = QAction(self)
        act_cal.setShortcut(QKeySequence("Ctrl+M"))
        act_cal.triggered.connect(lambda: self._switch_view(1))
        self.addAction(act_cal)

        # Ctrl+T: Transactions (index 2)
        act_trans = QAction(self)
        act_trans.setShortcut(QKeySequence("Ctrl+T"))
        act_trans.triggered.connect(lambda: self._switch_view(2))
        self.addAction(act_trans)

        # Ctrl+N: Add Transaction (index 3)
        act_new = QAction(self)
        act_new.setShortcut(QKeySequence("Ctrl+N"))
        act_new.triggered.connect(lambda: self._switch_view(3))
        self.addAction(act_new)

        # Ctrl+A: Analytics (index 4)
        act_ana = QAction(self)
        act_ana.setShortcut(QKeySequence("Ctrl+A"))
        act_ana.triggered.connect(lambda: self._switch_view(4))
        self.addAction(act_ana)

        # Ctrl+,: Settings (index 5)
        act_set = QAction(self)
        act_set.setShortcut(QKeySequence("Ctrl+,"))
        act_set.triggered.connect(lambda: self._switch_view(5))
        self.addAction(act_set)

        # F5: Refresh
        act_ref = QAction(self)
        act_ref.setShortcut(QKeySequence("F5"))
        act_ref.triggered.connect(self.refresh_all_views)
        self.addAction(act_ref)

