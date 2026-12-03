"""
Modern QSS stylesheets for Light and Dark themes.
Includes typography, cards, badges, buttons, tables, dropdowns, and sidebar navigation.
"""

from expense_tracker.config import get_assets_dir


def _arrow_url(filename: str) -> str:
    return (get_assets_dir() / filename).as_posix()


def get_light_theme() -> str:
    arrow_light = _arrow_url("arrow_down.svg")
    return f"""
    /* Global Application Styles - Light Theme */
    * {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Roboto', sans-serif;
        font-size: 13px;
        color: #1E293B;
    }}

    QMainWindow, QDialog {{
        background-color: #F8FAFC;
    }}

    QWidget#centralWidget {{
        background-color: #F8FAFC;
    }}

    /* Sidebar Navigation */
    QWidget#sidebar {{
        background-color: #0F172A;
        border-right: 1px solid #1E293B;
    }}

    QLabel#appTitle {{
        font-size: 15px;
        font-weight: 700;
        color: #FFFFFF;
        padding: 4px;
    }}

    QLabel#appSubtitle {{
        font-size: 11px;
        color: #94A3B8;
        padding-left: 4px;
        margin-bottom: 8px;
    }}

    QPushButton.nav-button {{
        text-align: left;
        padding: 10px 16px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: #94A3B8;
        font-size: 13px;
        font-weight: 600;
        margin: 2px 8px;
    }}

    QPushButton.nav-button:hover {{
        background-color: #1E293B;
        color: #F8FAFC;
    }}

    QPushButton.nav-button:checked {{
        background-color: #2563EB;
        color: #FFFFFF;
        font-weight: 700;
    }}

    /* Modern Card Container */
    QFrame.stat-card {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 14px;
    }}

    QFrame.stat-card[compactCard="true"] {{
        border-radius: 10px;
        padding: 4px;
    }}

    QFrame.stat-card:hover {{
        border: 1px solid #CBD5E1;
    }}

    QLabel.stat-title {{
        font-size: 11px;
        font-weight: 700;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }}

    QLabel.stat-title-compact {{
        font-size: 10px;
        font-weight: 700;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }}

    QLabel.stat-value {{
        font-size: 20px;
        font-weight: 700;
        color: #0F172A;
        margin-top: 4px;
        margin-bottom: 2px;
    }}

    QLabel.stat-value-compact {{
        font-size: 15px;
        font-weight: 700;
        color: #0F172A;
        margin-top: 1px;
        margin-bottom: 1px;
    }}

    QLabel.stat-value-prominent {{
        font-size: 23px;
        font-weight: 800;
        color: #1E3A8A;
        margin-top: 4px;
        margin-bottom: 2px;
    }}

    QLabel.stat-sub {{
        font-size: 11px;
        color: #64748B;
    }}

    QLabel.stat-sub-compact {{
        font-size: 10px;
        color: #64748B;
    }}

    QLabel.filter-label {{
        font-weight: 600;
        color: #475569;
    }}

    /* Headers and Titles */
    QLabel.page-title {{
        font-size: 22px;
        font-weight: 700;
        color: #0F172A;
    }}

    QLabel.page-subtitle {{
        font-size: 13px;
        color: #64748B;
    }}

    QLabel.section-title {{
        font-size: 16px;
        font-weight: 700;
        color: #1E293B;
        margin-top: 6px;
        margin-bottom: 4px;
    }}

    /* Buttons */
    QPushButton.btn-primary {{
        background-color: #2563EB;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-primary:hover {{
        background-color: #1D4ED8;
    }}

    QPushButton.btn-primary:pressed {{
        background-color: #1E40AF;
    }}

    QPushButton.btn-secondary {{
        background-color: #FFFFFF;
        color: #334155;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 8px 14px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-secondary:hover {{
        background-color: #F1F5F9;
        border-color: #94A3B8;
    }}

    QPushButton.btn-secondary[activeFilter="true"] {{
        background-color: #EFF6FF;
        border-color: #3B82F6;
        color: #1D4ED8;
    }}

    QPushButton.btn-success {{
        background-color: #16A34A;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-success:hover {{
        background-color: #15803D;
    }}

    QPushButton.btn-danger {{
        background-color: #DC2626;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton.btn-danger:hover {{
        background-color: #B91C1C;
    }}

    QPushButton.btn-danger:disabled {{
        background-color: #F1F5F9;
        color: #94A3B8;
        border: 1px solid #E2E8F0;
    }}

    QPushButton.btn-action {{
        background-color: #F1F5F9;
        color: #334155;
        border: 1px solid #E2E8F0;
        border-radius: 4px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton.btn-action:hover {{
        background-color: #E2E8F0;
        color: #0F172A;
    }}

    /* Form Controls & Inputs */
    QLineEdit, QDateEdit, QSpinBox, QDoubleSpinBox {{
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 5px 10px;
        min-height: 32px;
        selection-background-color: #3B82F6;
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QDateEdit:focus, QDoubleSpinBox:focus {{
        border: 2px solid #3B82F6;
        padding: 4px 9px;
    }}

    QDateEdit:disabled, QLineEdit:disabled {{
        background-color: #F1F5F9;
        color: #94A3B8;
        border-color: #E2E8F0;
    }}

    QLineEdit.readonly-path {{
        background-color: #F1F5F9;
        color: #334155;
        font-family: monospace;
    }}

    QDateEdit::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border-left: 1px solid #E2E8F0;
        border-top-right-radius: 5px;
        border-bottom-right-radius: 5px;
        background-color: #F1F5F9;
    }}

    QDateEdit::drop-down:hover {{
        background-color: #DBEAFE;
    }}

    QDateEdit::down-arrow {{
        image: url({arrow_light});
        width: 11px;
        height: 11px;
    }}

    /* Modern Dropdowns */
    QComboBox {{
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
        padding: 5px 32px 5px 12px;
        min-height: 32px;
        font-weight: 500;
        selection-background-color: #DBEAFE;
        selection-color: #1E40AF;
    }}

    QComboBox:hover {{
        border-color: #3B82F6;
        background-color: #F8FAFC;
    }}

    QComboBox:focus {{
        border: 2px solid #2563EB;
        padding: 4px 31px 4px 11px;
    }}

    QComboBox[txType="credit"] {{
        background-color: #F0FDF4;
        color: #15803D;
        border: 1px solid #86EFAC;
        font-weight: 700;
    }}

    QComboBox[txType="debit"] {{
        background-color: #FEF2F2;
        color: #B91C1C;
        border: 1px solid #FECACA;
        font-weight: 700;
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: 1px solid #E2E8F0;
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: #F1F5F9;
    }}

    QComboBox::drop-down:hover {{
        background-color: #DBEAFE;
    }}

    QComboBox::down-arrow {{
        image: url({arrow_light});
        width: 12px;
        height: 12px;
    }}

    QComboBox QAbstractItemView, QComboBox QListView {{
        background-color: #FFFFFF;
        background: #FFFFFF;
        color: #0F172A;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
        padding: 4px;
        selection-background-color: #DBEAFE;
        selection-color: #1E40AF;
        outline: none;
    }}

    QComboBox QAbstractItemView::item, QComboBox QListView::item {{
        background-color: #FFFFFF;
        background: #FFFFFF;
        color: #0F172A;
        min-height: 34px;
        padding: 6px 12px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: 500;
    }}

    QComboBox QAbstractItemView::item:hover, QComboBox QListView::item:hover {{
        background-color: #EFF6FF;
        background: #EFF6FF;
        color: #1D4ED8;
    }}

    QComboBox QAbstractItemView::item:selected, QComboBox QListView::item:selected {{
        background-color: #DBEAFE;
        background: #DBEAFE;
        color: #1E40AF;
        font-weight: 700;
    }}

    /* Distinct Period / Month Selector Dropdown */
    QComboBox.combo-period, QComboBox#periodCombo {{
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1.5px solid #93C5FD;
        border-radius: 8px;
        padding: 6px 38px 6px 16px;
        min-height: 40px;
        font-size: 15px;
        font-weight: 700;
    }}

    QComboBox.combo-period:hover, QComboBox#periodCombo:hover {{
        background-color: #DBEAFE;
        border-color: #3B82F6;
    }}

    QComboBox.combo-period:focus, QComboBox#periodCombo:focus {{
        border: 2px solid #2563EB;
        background-color: #EFF6FF;
    }}

    QComboBox.combo-period::drop-down, QComboBox#periodCombo::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 32px;
        border-left: 1.5px solid #BFDBFE;
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: #DBEAFE;
    }}

    QComboBox.combo-period::drop-down:hover, QComboBox#periodCombo::drop-down:hover {{
        background-color: #BFDBFE;
    }}

    QComboBox.combo-period::down-arrow, QComboBox#periodCombo::down-arrow {{
        image: url({arrow_light});
        width: 14px;
        height: 14px;
    }}

    QComboBox#periodCombo QAbstractItemView, QComboBox#periodCombo QListView {{
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1px solid #93C5FD;
        border-radius: 8px;
        padding: 4px;
        selection-background-color: #DBEAFE;
        selection-color: #1E40AF;
    }}

    /* Period Activity Badge */
    QLabel#periodBadge {{
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
        border-radius: 10px;
        padding: 3px 12px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#periodBadge[badgeMode="month"] {{
        background-color: #F0FDF4;
        color: #15803D;
        border: 1px solid #BBF7D0;
    }}

    /* Preview Box */
    QFrame#previewBox {{
        background-color: #F8FAFC;
        border: 1px dashed #CBD5E1;
        border-radius: 8px;
        padding: 12px;
    }}

    QLabel#previewLabel {{
        color: #475569;
        font-weight: 600;
    }}

    /* Menus (Calendar month dropdown, context menus) */
    QMenu {{
        background-color: #FFFFFF;
        color: #0F172A;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
        padding: 4px;
    }}

    QMenu::item {{
        padding: 6px 18px;
        border-radius: 5px;
    }}

    QMenu::item:selected {{
        background-color: #DBEAFE;
        color: #1E40AF;
    }}

    /* Calendar Widget in Popups */
    QCalendarWidget {{
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 10px;
    }}

    QCalendarWidget QWidget#qt_calendar_navigationbar {{
        background-color: #F8FAFC;
        border-bottom: 1px solid #E2E8F0;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        padding: 4px;
    }}

    QCalendarWidget QToolButton {{
        height: 28px;
        color: #1D4ED8;
        font-size: 12px;
        font-weight: 700;
        background-color: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-radius: 6px;
        margin: 2px;
        padding: 2px 8px;
    }}

    QCalendarWidget QToolButton:hover {{
        background-color: #DBEAFE;
        border-color: #3B82F6;
    }}

    QCalendarWidget QSpinBox {{
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
        border-radius: 6px;
        font-weight: 700;
        padding: 2px 6px;
    }}

    QCalendarWidget QTableView {{
        background-color: #FFFFFF;
        color: #0F172A;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
        alternate-background-color: #F8FAFC;
        border: none;
    }}

    QCalendarWidget QTableView:item:hover {{
        background-color: #EFF6FF;
        color: #1D4ED8;
        border-radius: 4px;
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid #E2E8F0;
        background-color: #FFFFFF;
        border-radius: 8px;
    }}

    QTabBar::tab {{
        background: #F1F5F9;
        color: #475569;
        font-weight: 600;
        padding: 10px 20px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 4px;
    }}

    QTabBar::tab:selected {{
        background: #FFFFFF;
        color: #2563EB;
        border-bottom: 2px solid #2563EB;
    }}

    /* Table Action Buttons */
    QPushButton.btn-tbl-edit {{
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tbl-edit:hover {{
        background-color: #DBEAFE;
        border-color: #93C5FD;
        color: #1E40AF;
    }}

    QPushButton.btn-tbl-edit:pressed {{
        background-color: #BFDBFE;
    }}

    QPushButton.btn-tbl-delete {{
        background-color: #FEF2F2;
        color: #DC2626;
        border: 1px solid #FECACA;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tbl-delete:hover {{
        background-color: #FEE2E2;
        border-color: #FCA5A5;
        color: #B91C1C;
    }}

    QPushButton.btn-tbl-delete:pressed {{
        background-color: #FECACA;
    }}

    /* Quick Tag Pills */
    QPushButton.btn-tag-pill {{
        background-color: #F1F5F9;
        color: #334155;
        border: 1px solid #CBD5E1;
        border-radius: 13px;
        padding: 3px 12px;
        font-size: 11px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tag-pill:hover {{
        background-color: #E2E8F0;
        border-color: #94A3B8;
        color: #0F172A;
    }}

    QPushButton.btn-tag-pill:pressed {{
        background-color: #CBD5E1;
    }}

    /* Edit Dialog */
    QFrame#editCard {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
    }}

    /* Month Banner */
    QFrame#monthBanner {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
    }}

    QFrame#navigationCard {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
    }}

    QFrame#navigationCard QPushButton {{
        min-height: 38px;
        padding: 0px 14px;
        border-radius: 7px;
    }}

    QLabel#dialogTitle {{
        font-size: 18px;
        font-weight: 800;
        color: #0F172A;
    }}

    QLabel#dialogSub {{
        font-size: 12px;
        color: #64748B;
    }}

    QLabel.dialog-label {{
        font-size: 13px;
        font-weight: 600;
        color: #334155;
    }}

    /* Tables */
    QTableWidget {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        gridline-color: #F1F5F9;
        selection-background-color: #EFF6FF;
        selection-color: #1E3A8A;
        alternate-background-color: #F8FAFC;
    }}

    QHeaderView::section {{
        background-color: #F1F5F9;
        color: #475569;
        font-weight: 700;
        font-size: 12px;
        border: none;
        border-bottom: 2px solid #CBD5E1;
        padding: 8px 6px;
    }}

    QTableWidget::item {{
        padding: 6px 8px;
        border-bottom: 1px solid #F1F5F9;
    }}

    /* Compact Informative Transaction Ledger & Summary Strip */
    QToolTip {{
        background-color: #FFFFFF;
        color: #000000;
        border: 1px solid #94A3B8;
        border-radius: 6px;
        padding: 6px 8px;
        font-size: 12px;
    }}

    QFrame#txSummaryStrip {{
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 4px 10px;
    }}

    QTableWidget#transactionsTable QHeaderView::section {{
        font-size: 11px;
        padding: 6px 5px;
    }}

    QTableWidget#transactionsTable::item {{
        padding: 3px 6px;
        font-size: 12px;
        border-bottom: 1px solid #F1F5F9;
    }}

    QTableWidget#transactionsTable::item:hover {{
        background-color: #FFFFFF;
        color: #000000;
    }}

    QTableWidget#transactionsTable QPushButton.btn-tbl-edit,
    QTableWidget#transactionsTable QPushButton.btn-tbl-delete {{
        padding: 2px 7px;
        font-size: 11px;
        min-height: 22px;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: #F1F5F9;
        width: 10px;
        border-radius: 5px;
    }}

    QScrollBar::handle:vertical {{
        background: #CBD5E1;
        border-radius: 5px;
        min-height: 20px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: #94A3B8;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    /* Bulk Selection Bar & Checkboxes */
    QFrame#bulkActionBar {{
        background-color: #EFF6FF;
        border: 1px solid #93C5FD;
        border-radius: 10px;
        padding: 6px 10px;
    }}

    QLabel#bulkSummaryLabel {{
        font-size: 13px;
        font-weight: 700;
        color: #1E40AF;
    }}

    QCheckBox {{
        spacing: 6px;
        font-weight: 600;
        color: #1E293B;
    }}

    QCheckBox::indicator, QTableWidget::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1.5px solid #94A3B8;
        background-color: #FFFFFF;
    }}

    QCheckBox::indicator:hover, QTableWidget::indicator:hover {{
        border-color: #2563EB;
        background-color: #EFF6FF;
    }}

    QCheckBox::indicator:checked, QTableWidget::indicator:checked {{
        background-color: #2563EB;
        border-color: #2563EB;
    }}

    /* GroupBoxes */
    QGroupBox {{
        font-weight: 700;
        font-size: 13px;
        color: #1E293B;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 14px;
        background-color: #FFFFFF;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 4px;
    }}
    """


def get_dark_theme() -> str:
    arrow_dark = _arrow_url("arrow_down_dark.svg")
    return f"""
    /* Global Application Styles - Dark Theme */
    * {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Roboto', sans-serif;
        font-size: 13px;
        color: #F1F5F9;
    }}

    QMainWindow, QDialog {{
        background-color: #0F172A;
    }}

    QWidget#centralWidget {{
        background-color: #0F172A;
    }}

    /* Sidebar Navigation */
    QWidget#sidebar {{
        background-color: #020617;
        border-right: 1px solid #1E293B;
    }}

    QLabel#appTitle {{
        font-size: 15px;
        font-weight: 700;
        color: #FFFFFF;
        padding: 4px;
    }}

    QLabel#appSubtitle {{
        font-size: 11px;
        color: #64748B;
        padding-left: 4px;
        margin-bottom: 8px;
    }}

    QPushButton.nav-button {{
        text-align: left;
        padding: 10px 16px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: #94A3B8;
        font-size: 13px;
        font-weight: 600;
        margin: 2px 8px;
    }}

    QPushButton.nav-button:hover {{
        background-color: #1E293B;
        color: #F8FAFC;
    }}

    QPushButton.nav-button:checked {{
        background-color: #2563EB;
        color: #FFFFFF;
        font-weight: 700;
    }}

    /* Modern Card Container */
    QFrame.stat-card {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 14px;
    }}

    QFrame.stat-card[compactCard="true"] {{
        border-radius: 10px;
        padding: 4px;
    }}

    QFrame.stat-card:hover {{
        border: 1px solid #475569;
    }}

    QLabel.stat-title {{
        font-size: 11px;
        font-weight: 700;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }}

    QLabel.stat-title-compact {{
        font-size: 10px;
        font-weight: 700;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }}

    QLabel.stat-value {{
        font-size: 20px;
        font-weight: 700;
        color: #F8FAFC;
        margin-top: 4px;
        margin-bottom: 2px;
    }}

    QLabel.stat-value-compact {{
        font-size: 15px;
        font-weight: 700;
        color: #F8FAFC;
        margin-top: 1px;
        margin-bottom: 1px;
    }}

    QLabel.stat-value-prominent {{
        font-size: 23px;
        font-weight: 800;
        color: #60A5FA;
        margin-top: 4px;
        margin-bottom: 2px;
    }}

    QLabel.stat-sub {{
        font-size: 11px;
        color: #94A3B8;
    }}

    QLabel.stat-sub-compact {{
        font-size: 10px;
        color: #94A3B8;
    }}

    QLabel.filter-label {{
        font-weight: 600;
        color: #CBD5E1;
    }}

    /* Headers and Titles */
    QLabel.page-title {{
        font-size: 22px;
        font-weight: 700;
        color: #F8FAFC;
    }}

    QLabel.page-subtitle {{
        font-size: 13px;
        color: #94A3B8;
    }}

    QLabel.section-title {{
        font-size: 16px;
        font-weight: 700;
        color: #E2E8F0;
        margin-top: 6px;
        margin-bottom: 4px;
    }}

    /* Buttons */
    QPushButton.btn-primary {{
        background-color: #2563EB;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-primary:hover {{
        background-color: #3B82F6;
    }}

    QPushButton.btn-primary:pressed {{
        background-color: #1D4ED8;
    }}

    QPushButton.btn-secondary {{
        background-color: #1E293B;
        color: #E2E8F0;
        border: 1px solid #475569;
        border-radius: 6px;
        padding: 8px 14px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-secondary:hover {{
        background-color: #334155;
        border-color: #64748B;
    }}

    QPushButton.btn-secondary[activeFilter="true"] {{
        background-color: #1E3A8A;
        border-color: #3B82F6;
        color: #DBEAFE;
    }}

    QPushButton.btn-success {{
        background-color: #16A34A;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 8px 16px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton.btn-success:hover {{
        background-color: #22C55E;
    }}

    QPushButton.btn-danger {{
        background-color: #DC2626;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton.btn-danger:hover {{
        background-color: #EF4444;
    }}

    QPushButton.btn-danger:disabled {{
        background-color: #1E293B;
        color: #64748B;
        border: 1px solid #334155;
    }}

    QPushButton.btn-action {{
        background-color: #334155;
        color: #F1F5F9;
        border: 1px solid #475569;
        border-radius: 4px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton.btn-action:hover {{
        background-color: #475569;
        color: #FFFFFF;
    }}

    /* Form Controls & Inputs */
    QLineEdit, QDateEdit, QSpinBox, QDoubleSpinBox {{
        background-color: #1E293B;
        color: #F8FAFC;
        border: 1px solid #475569;
        border-radius: 6px;
        padding: 5px 10px;
        min-height: 32px;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QDateEdit:focus, QDoubleSpinBox:focus {{
        border: 2px solid #60A5FA;
        padding: 4px 9px;
    }}

    QDateEdit:disabled, QLineEdit:disabled {{
        background-color: #0F172A;
        color: #64748B;
        border-color: #334155;
    }}

    QLineEdit.readonly-path {{
        background-color: #0F172A;
        color: #CBD5E1;
        font-family: monospace;
    }}

    QDateEdit::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border-left: 1px solid #475569;
        border-top-right-radius: 5px;
        border-bottom-right-radius: 5px;
        background-color: #334155;
    }}

    QDateEdit::drop-down:hover {{
        background-color: #475569;
    }}

    QDateEdit::down-arrow {{
        image: url({arrow_dark});
        width: 11px;
        height: 11px;
    }}

    /* Modern Dropdowns */
    QComboBox {{
        background-color: #1E293B;
        color: #F8FAFC;
        border: 1px solid #475569;
        border-radius: 8px;
        padding: 5px 32px 5px 12px;
        min-height: 32px;
        font-weight: 500;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
    }}

    QComboBox:hover {{
        border-color: #60A5FA;
        background-color: #334155;
    }}

    QComboBox:focus {{
        border: 2px solid #3B82F6;
        padding: 4px 31px 4px 11px;
    }}

    QComboBox[txType="credit"] {{
        background-color: #052E16;
        color: #4ADE80;
        border: 1px solid #16A34A;
        font-weight: 700;
    }}

    QComboBox[txType="debit"] {{
        background-color: #450A0A;
        color: #FCA5A5;
        border: 1px solid #DC2626;
        font-weight: 700;
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: 1px solid #475569;
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: #334155;
    }}

    QComboBox::drop-down:hover {{
        background-color: #475569;
    }}

    QComboBox::down-arrow {{
        image: url({arrow_dark});
        width: 12px;
        height: 12px;
    }}

    QComboBox QAbstractItemView, QComboBox QListView {{
        background-color: #1E293B;
        background: #1E293B;
        color: #F8FAFC;
        border: 1px solid #475569;
        border-radius: 8px;
        padding: 4px;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
        outline: none;
    }}

    QComboBox QAbstractItemView::item, QComboBox QListView::item {{
        background-color: #1E293B;
        background: #1E293B;
        color: #F8FAFC;
        min-height: 34px;
        padding: 6px 12px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: 500;
    }}

    QComboBox QAbstractItemView::item:hover, QComboBox QListView::item:hover {{
        background-color: #334155;
        background: #334155;
        color: #93C5FD;
    }}

    QComboBox QAbstractItemView::item:selected, QComboBox QListView::item:selected {{
        background-color: #2563EB;
        background: #2563EB;
        color: #FFFFFF;
        font-weight: 700;
    }}

    /* Distinct Period / Month Selector Dropdown */
    QComboBox.combo-period, QComboBox#periodCombo {{
        background-color: #1E3A8A;
        color: #EFF6FF;
        border: 1.5px solid #3B82F6;
        border-radius: 8px;
        padding: 6px 38px 6px 16px;
        min-height: 40px;
        font-size: 15px;
        font-weight: 700;
    }}

    QComboBox.combo-period:hover, QComboBox#periodCombo:hover {{
        background-color: #2563EB;
        color: #FFFFFF;
        border-color: #60A5FA;
    }}

    QComboBox.combo-period:focus, QComboBox#periodCombo:focus {{
        border: 2px solid #60A5FA;
    }}

    QComboBox.combo-period::drop-down, QComboBox#periodCombo::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 32px;
        border-left: 1.5px solid #3B82F6;
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: #2563EB;
    }}

    QComboBox.combo-period::drop-down:hover, QComboBox#periodCombo::drop-down:hover {{
        background-color: #1D4ED8;
    }}

    QComboBox.combo-period::down-arrow, QComboBox#periodCombo::down-arrow {{
        image: url({arrow_dark});
        width: 14px;
        height: 14px;
    }}

    QComboBox#periodCombo QAbstractItemView, QComboBox#periodCombo QListView {{
        background-color: #1E293B;
        color: #F8FAFC;
        border: 1px solid #3B82F6;
        border-radius: 8px;
        padding: 4px;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
    }}

    /* Period Activity Badge */
    QLabel#periodBadge {{
        background-color: #1E3A8A;
        color: #DBEAFE;
        border: 1px solid #3B82F6;
        border-radius: 10px;
        padding: 3px 12px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#periodBadge[badgeMode="month"] {{
        background-color: #052E16;
        color: #86EFAC;
        border: 1px solid #16A34A;
    }}

    /* Preview Box */
    QFrame#previewBox {{
        background-color: #0F172A;
        border: 1px dashed #475569;
        border-radius: 8px;
        padding: 12px;
    }}

    QLabel#previewLabel {{
        color: #CBD5E1;
        font-weight: 600;
    }}

    /* Menus (Calendar month dropdown, context menus) */
    QMenu {{
        background-color: #1E293B;
        color: #F8FAFC;
        border: 1px solid #475569;
        border-radius: 8px;
        padding: 4px;
    }}

    QMenu::item {{
        padding: 6px 18px;
        border-radius: 5px;
    }}

    QMenu::item:selected {{
        background-color: #2563EB;
        color: #FFFFFF;
    }}

    /* Calendar Widget in Popups */
    QCalendarWidget {{
        background-color: #1E293B;
        border: 1px solid #475569;
        border-radius: 10px;
    }}

    QCalendarWidget QWidget#qt_calendar_navigationbar {{
        background-color: #0F172A;
        border-bottom: 1px solid #334155;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        padding: 4px;
    }}

    QCalendarWidget QToolButton {{
        height: 28px;
        color: #DBEAFE;
        font-size: 12px;
        font-weight: 700;
        background-color: #1E3A8A;
        border: 1px solid #3B82F6;
        border-radius: 6px;
        margin: 2px;
        padding: 2px 8px;
    }}

    QCalendarWidget QToolButton:hover {{
        background-color: #2563EB;
        color: #FFFFFF;
    }}

    QCalendarWidget QSpinBox {{
        background-color: #1E3A8A;
        color: #DBEAFE;
        border: 1px solid #3B82F6;
        border-radius: 6px;
        font-weight: 700;
        padding: 2px 6px;
    }}

    QCalendarWidget QTableView {{
        background-color: #1E293B;
        color: #F1F5F9;
        selection-background-color: #2563EB;
        selection-color: #FFFFFF;
        alternate-background-color: #162032;
        border: none;
    }}

    QCalendarWidget QTableView:item:hover {{
        background-color: #334155;
        color: #60A5FA;
        border-radius: 4px;
    }}

    /* Tabs */
    QTabWidget::pane {{
        border: 1px solid #334155;
        background-color: #1E293B;
        border-radius: 8px;
    }}

    QTabBar::tab {{
        background: #0F172A;
        color: #94A3B8;
        font-weight: 600;
        padding: 10px 20px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 4px;
    }}

    QTabBar::tab:selected {{
        background: #1E293B;
        color: #60A5FA;
        border-bottom: 2px solid #60A5FA;
    }}

    QFrame#navigationCard {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 12px;
    }}

    QFrame#navigationCard QPushButton {{
        min-height: 38px;
        padding: 0px 14px;
        border-radius: 7px;
    }}

    /* Table Action Buttons */
    QPushButton.btn-tbl-edit {{
        background-color: #1E3A8A;
        color: #DBEAFE;
        border: 1px solid #3B82F6;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tbl-edit:hover {{
        background-color: #2563EB;
        color: #FFFFFF;
    }}

    QPushButton.btn-tbl-edit:pressed {{
        background-color: #1D4ED8;
    }}

    QPushButton.btn-tbl-delete {{
        background-color: #7F1D1D;
        color: #FEE2E2;
        border: 1px solid #EF4444;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tbl-delete:hover {{
        background-color: #991B1B;
        color: #FFFFFF;
    }}

    QPushButton.btn-tbl-delete:pressed {{
        background-color: #DC2626;
    }}

    /* Quick Tag Pills */
    QPushButton.btn-tag-pill {{
        background-color: #334155;
        color: #F1F5F9;
        border: 1px solid #475569;
        border-radius: 13px;
        padding: 3px 12px;
        font-size: 11px;
        font-weight: 600;
        min-height: 26px;
    }}

    QPushButton.btn-tag-pill:hover {{
        background-color: #475569;
        border-color: #64748B;
        color: #FFFFFF;
    }}

    QPushButton.btn-tag-pill:pressed {{
        background-color: #64748B;
    }}

    /* Edit Dialog */
    QFrame#editCard {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 12px;
    }}

    /* Month Banner */
    QFrame#monthBanner {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 8px;
    }}

    QLabel#dialogTitle {{
        font-size: 18px;
        font-weight: 800;
        color: #F8FAFC;
    }}

    QLabel#dialogSub {{
        font-size: 12px;
        color: #94A3B8;
    }}

    QLabel.dialog-label {{
        font-size: 13px;
        font-weight: 600;
        color: #CBD5E1;
    }}

    /* Tables */
    QTableWidget {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 8px;
        gridline-color: #334155;
        selection-background-color: #1E3A8A;
        selection-color: #FFFFFF;
        alternate-background-color: #162032;
    }}

    QHeaderView::section {{
        background-color: #0F172A;
        color: #94A3B8;
        font-weight: 700;
        font-size: 12px;
        border: none;
        border-bottom: 2px solid #334155;
        padding: 8px 6px;
    }}

    QTableWidget::item {{
        padding: 6px 8px;
        border-bottom: 1px solid #334155;
    }}

    /* Compact Informative Transaction Ledger & Summary Strip */
    QToolTip {{
        background-color: #FFFFFF;
        color: #000000;
        border: 1px solid #94A3B8;
        border-radius: 6px;
        padding: 6px 8px;
        font-size: 12px;
    }}

    QFrame#txSummaryStrip {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 4px 10px;
    }}

    QTableWidget#transactionsTable QHeaderView::section {{
        font-size: 11px;
        padding: 6px 5px;
    }}

    QTableWidget#transactionsTable::item {{
        padding: 3px 6px;
        font-size: 12px;
        border-bottom: 1px solid #334155;
    }}

    QTableWidget#transactionsTable::item:hover {{
        background-color: #FFFFFF;
        color: #000000;
    }}

    QTableWidget#transactionsTable QPushButton.btn-tbl-edit,
    QTableWidget#transactionsTable QPushButton.btn-tbl-delete {{
        padding: 2px 7px;
        font-size: 11px;
        min-height: 22px;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: #0F172A;
        width: 10px;
        border-radius: 5px;
    }}

    QScrollBar::handle:vertical {{
        background: #334155;
        border-radius: 5px;
        min-height: 20px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: #475569;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    /* Bulk Selection Bar & Checkboxes */
    QFrame#bulkActionBar {{
        background-color: #1E3A8A;
        border: 1px solid #3B82F6;
        border-radius: 10px;
        padding: 6px 10px;
    }}

    QLabel#bulkSummaryLabel {{
        font-size: 13px;
        font-weight: 700;
        color: #EFF6FF;
    }}

    QCheckBox {{
        spacing: 6px;
        font-weight: 600;
        color: #F1F5F9;
    }}

    QCheckBox::indicator, QTableWidget::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1.5px solid #64748B;
        background-color: #0F172A;
    }}

    QCheckBox::indicator:hover, QTableWidget::indicator:hover {{
        border-color: #60A5FA;
        background-color: #1E293B;
    }}

    QCheckBox::indicator:checked, QTableWidget::indicator:checked {{
        background-color: #2563EB;
        border-color: #60A5FA;
    }}

    /* GroupBoxes */
    QGroupBox {{
        font-weight: 700;
        font-size: 13px;
        color: #F8FAFC;
        border: 1px solid #334155;
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 14px;
        background-color: #1E293B;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 4px;
    }}
    """

