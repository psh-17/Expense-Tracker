"""
Settings view for Initial Balance configuration, theme toggle (Light/Dark),
database backup & restore, and application diagnostics.
"""

from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.config import APP_NAME, APP_VERSION, DEFAULT_INITIAL_BALANCE
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.formatters import format_currency


class SettingsView(QWidget):
    """
    Settings and Configuration View:
    - Initial balance editor with immediate ledger balance recalculation.
    - Theme switcher: Light / Dark mode.
    - Database backup & restore operations.
    - Database path & application metadata display.
    """

    theme_changed = Signal(str)  # Emits "light" or "dark"
    data_changed = Signal()  # Emitted when balance or database changes to refresh dashboard/ledger
    categories_changed = Signal()  # Emitted when categories are added or removed

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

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

        # Header Title
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        self.title_label = QLabel("Settings & Maintenance")
        self.title_label.setProperty("class", "page-title")
        self.subtitle_label = QLabel("Configure initial balance, theme preferences, and manage database backups.")
        self.subtitle_label.setProperty("class", "page-subtitle")

        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        main_layout.addLayout(title_box)

        # 1. Initial Balance Management Group
        grp_balance = QGroupBox("Initial Starting Balance")
        bal_layout = QVBoxLayout(grp_balance)
        bal_layout.setContentsMargins(18, 16, 18, 16)
        bal_layout.setSpacing(12)

        bal_desc = QLabel(
            "The initial balance is the foundation for all running balance calculations. "
            "Changing this value will automatically recalculate every transaction's Previous and Net Balance."
        )
        bal_desc.setWordWrap(True)
        bal_desc.setProperty("class", "page-subtitle")
        bal_layout.addWidget(bal_desc)

        bal_input_row = QHBoxLayout()
        bal_input_row.setSpacing(12)

        lbl_input = QLabel("Initial Balance (₹):")
        lbl_input.setProperty("class", "dialog-label")
        self.spin_initial_balance = QDoubleSpinBox()
        self.spin_initial_balance.setRange(-999999999.99, 999999999.99)
        self.spin_initial_balance.setDecimals(2)
        self.spin_initial_balance.setPrefix("₹ ")
        self.spin_initial_balance.setFixedWidth(180)

        self.btn_save_balance = QPushButton("Save & Recalculate")
        self.btn_save_balance.setProperty("class", "btn-primary")
        self.btn_save_balance.clicked.connect(self._save_initial_balance)

        self.btn_reset_default_bal = QPushButton("Reset Default")
        self.btn_reset_default_bal.setToolTip(f"Reset initial balance to ₹{DEFAULT_INITIAL_BALANCE:,.2f}")
        self.btn_reset_default_bal.setProperty("class", "btn-secondary")
        self.btn_reset_default_bal.clicked.connect(self._reset_default_balance)

        bal_input_row.addWidget(lbl_input)
        bal_input_row.addWidget(self.spin_initial_balance)
        bal_input_row.addWidget(self.btn_save_balance)
        bal_input_row.addWidget(self.btn_reset_default_bal)
        bal_input_row.addStretch()

        bal_layout.addLayout(bal_input_row)
        main_layout.addWidget(grp_balance)

        # 2. Appearance & Theme Group
        grp_theme = QGroupBox("Theme & Appearance")
        theme_layout = QVBoxLayout(grp_theme)
        theme_layout.setContentsMargins(18, 16, 18, 16)
        theme_layout.setSpacing(10)

        theme_desc = QLabel("Switch between clean Light mode and high-contrast Dark mode.")
        theme_desc.setProperty("class", "page-subtitle")
        theme_layout.addWidget(theme_desc)

        theme_btn_row = QHBoxLayout()
        theme_btn_row.setSpacing(12)

        self.btn_theme_light = QPushButton("☀️ Light Theme")
        self.btn_theme_light.setProperty("class", "btn-secondary")
        self.btn_theme_light.clicked.connect(lambda: self._set_theme("light"))

        self.btn_theme_dark = QPushButton("🌙 Dark Theme")
        self.btn_theme_dark.setProperty("class", "btn-secondary")
        self.btn_theme_dark.clicked.connect(lambda: self._set_theme("dark"))

        self.lbl_current_theme = QLabel("Current: Light")
        self.lbl_current_theme.setStyleSheet("font-weight: 600; color: #2563EB; padding-left: 10px;")

        theme_btn_row.addWidget(self.btn_theme_light)
        theme_btn_row.addWidget(self.btn_theme_dark)
        theme_btn_row.addWidget(self.lbl_current_theme)
        theme_btn_row.addStretch()

        theme_layout.addLayout(theme_btn_row)
        main_layout.addWidget(grp_theme)

        # 3. Category Management Group
        grp_cats = QGroupBox("Transaction Categories")
        cats_layout = QVBoxLayout(grp_cats)
        cats_layout.setContentsMargins(18, 16, 18, 16)
        cats_layout.setSpacing(12)

        cats_desc = QLabel(
            "Add custom real-life categories (e.g., Travel, Fitness, Pets) or remove unused custom categories."
        )
        cats_desc.setWordWrap(True)
        cats_desc.setProperty("class", "page-subtitle")
        cats_layout.addWidget(cats_desc)

        add_cat_row = QHBoxLayout()
        add_cat_row.setSpacing(10)
        self.input_new_category = QLineEdit()
        self.input_new_category.setPlaceholderText("Enter new category name...")
        self.input_new_category.setMaxLength(40)
        self.input_new_category.returnPressed.connect(self._add_category)

        self.btn_add_category = QPushButton("➕ Add Category")
        self.btn_add_category.setProperty("class", "btn-primary")
        self.btn_add_category.setCursor(Qt.PointingHandCursor)
        self.btn_add_category.clicked.connect(self._add_category)

        add_cat_row.addWidget(self.input_new_category, stretch=1)
        add_cat_row.addWidget(self.btn_add_category)
        cats_layout.addLayout(add_cat_row)

        manage_cat_row = QHBoxLayout()
        manage_cat_row.setSpacing(10)
        lbl_existing = QLabel("All Categories:")
        lbl_existing.setProperty("class", "dialog-label")
        self.combo_manage_categories = QComboBox()
        self.combo_manage_categories.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_manage_categories.setMinimumContentsLength(18)
        self.combo_manage_categories.currentIndexChanged.connect(self._on_manage_category_selected)

        self.btn_delete_category = QPushButton("🗑️ Delete Custom")
        self.btn_delete_category.setProperty("class", "btn-danger")
        self.btn_delete_category.setCursor(Qt.PointingHandCursor)
        self.btn_delete_category.clicked.connect(self._delete_selected_category)

        self.lbl_category_summary = QLabel("")
        self.lbl_category_summary.setProperty("class", "stat-sub")

        manage_cat_row.addWidget(lbl_existing)
        manage_cat_row.addWidget(self.combo_manage_categories, stretch=1)
        manage_cat_row.addWidget(self.btn_delete_category)
        manage_cat_row.addWidget(self.lbl_category_summary)
        cats_layout.addLayout(manage_cat_row)

        main_layout.addWidget(grp_cats)

        # 4. Database Backup & Restore Group
        grp_db = QGroupBox("Database Storage, Backup & Restore")
        db_layout = QVBoxLayout(grp_db)
        db_layout.setContentsMargins(18, 16, 18, 16)
        db_layout.setSpacing(12)

        # Path display
        path_box = QVBoxLayout()
        path_box.setSpacing(4)
        lbl_loc = QLabel("Active SQLite Database Location:")
        lbl_loc.setProperty("class", "dialog-label")
        self.lbl_db_path = QLineEdit(str(self.ledger_service.db.db_path))
        self.lbl_db_path.setReadOnly(True)
        self.lbl_db_path.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_db_path.setProperty("class", "readonly-path")
        path_box.addWidget(lbl_loc)
        path_box.addWidget(self.lbl_db_path)
        db_layout.addLayout(path_box)

        # Backup & restore buttons
        btn_db_row = QHBoxLayout()
        btn_db_row.setSpacing(12)

        btn_backup = QPushButton("💾 Backup Database (.db)")
        btn_backup.setProperty("class", "btn-secondary")
        btn_backup.clicked.connect(self._backup_db)

        btn_restore = QPushButton("🔄 Restore Database (.db)")
        btn_restore.setProperty("class", "btn-secondary")
        btn_restore.clicked.connect(self._restore_db)

        btn_db_row.addWidget(btn_backup)
        btn_db_row.addWidget(btn_restore)
        btn_db_row.addStretch()

        db_layout.addLayout(btn_db_row)
        main_layout.addWidget(grp_db)

        # 4. App Info & Diagnostic Card
        info_card = QFrame()
        info_card.setProperty("class", "stat-card")
        info_layout = QHBoxLayout(info_card)
        info_layout.setContentsMargins(16, 12, 16, 12)

        lbl_app_info = QLabel(
            f"<b>{APP_NAME}</b> v{APP_VERSION} | "
            f"Completely Offline | SQLite WAL Mode | Currency: Indian Rupee (₹ INR)"
        )
        lbl_app_info.setWordWrap(True)
        lbl_app_info.setStyleSheet("color: #64748B; font-size: 11px;")
        info_layout.addWidget(lbl_app_info, stretch=1)

        main_layout.addWidget(info_card)
        main_layout.addStretch()

    def refresh(self):
        """Load current settings values."""
        settings = self.ledger_service.get_settings()
        self.spin_initial_balance.setValue(settings.initial_balance)
        self.lbl_db_path.setText(str(self.ledger_service.db.db_path))
        self.lbl_current_theme.setText(f"Active: {settings.theme.capitalize()}")
        self._refresh_categories_ui()

    def _refresh_categories_ui(self):
        records = self.ledger_service.get_category_records()
        current_name = self.combo_manage_categories.currentData()

        self.combo_manage_categories.blockSignals(True)
        self.combo_manage_categories.clear()
        custom_count = 0
        for rec in records:
            tag = "Default" if rec["is_default"] else "Custom"
            if not rec["is_default"]:
                custom_count += 1
            label = f"{rec['name']} ({tag} • {rec['tx_count']} txns)"
            self.combo_manage_categories.addItem(label, rec)

        if current_name and isinstance(current_name, dict):
            for i in range(self.combo_manage_categories.count()):
                data = self.combo_manage_categories.itemData(i)
                if data and data["name"].lower() == current_name["name"].lower():
                    self.combo_manage_categories.setCurrentIndex(i)
                    break
        self.combo_manage_categories.blockSignals(False)

        self.lbl_category_summary.setText(f"{len(records)} total ({custom_count} custom)")
        self._on_manage_category_selected()

    def _on_manage_category_selected(self):
        data = self.combo_manage_categories.currentData()
        can_delete = bool(data and not data.get("is_default", True))
        self.btn_delete_category.setEnabled(can_delete)

    def _add_category(self):
        raw_name = self.input_new_category.text()
        try:
            added = self.ledger_service.add_category(raw_name)
            self.input_new_category.clear()
            self._refresh_categories_ui()
            for i in range(self.combo_manage_categories.count()):
                data = self.combo_manage_categories.itemData(i)
                if data and data["name"].lower() == added.lower():
                    self.combo_manage_categories.setCurrentIndex(i)
                    break
            QMessageBox.information(
                self,
                "Category Added",
                f"Category '{added}' has been added and is now available across all forms and filters.",
            )
            self.categories_changed.emit()
            self.data_changed.emit()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid Category", str(e))
            self.input_new_category.setFocus()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to add category:\n{str(e)}")

    def _delete_selected_category(self):
        data = self.combo_manage_categories.currentData()
        if not data or data.get("is_default", True):
            return

        cat_name = data["name"]
        tx_count = data.get("tx_count", 0)
        extra = (
            f"\n\n{tx_count} existing transaction(s) in this category will be moved to 'Other'."
            if tx_count > 0
            else ""
        )
        reply = QMessageBox.question(
            self,
            "Delete Custom Category",
            f"Delete custom category '{cat_name}'?{extra}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            if self.ledger_service.delete_category(cat_name):
                self._refresh_categories_ui()
                self.categories_changed.emit()
                self.data_changed.emit()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to delete category:\n{str(e)}")

    def _save_initial_balance(self):
        val = self.spin_initial_balance.value()
        try:
            self.ledger_service.update_initial_balance(val)
            QMessageBox.information(
                self,
                "Success",
                f"Initial balance updated to {format_currency(val)}.\n"
                f"All running balances across the application have been recalculated.",
            )
            self.data_changed.emit()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update initial balance:\n{str(e)}")

    def _reset_default_balance(self):
        self.spin_initial_balance.setValue(DEFAULT_INITIAL_BALANCE)
        self._save_initial_balance()

    def _set_theme(self, theme: str):
        self.ledger_service.update_theme(theme)
        self.lbl_current_theme.setText(f"Active: {theme.capitalize()}")
        self.theme_changed.emit(theme)

    def _backup_db(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "Backup SQLite Database",
            f"expense_tracker_backup.db",
            "SQLite Database (*.db);;All Files (*.*)",
        )
        if filepath:
            try:
                self.ledger_service.db.backup_database(Path(filepath))
                QMessageBox.information(
                    self,
                    "Backup Successful",
                    f"A complete, consistent SQLite database backup has been created:\n{filepath}",
                )
            except Exception as e:
                QMessageBox.critical(self, "Backup Failed", f"Database backup failed:\n{str(e)}")

    def _restore_db(self):
        reply = QMessageBox.warning(
            self,
            "Confirm Database Restore",
            "Restoring a database will replace all current transactions and settings with the selected backup.\n\n"
            "A safety backup of your existing data will be created automatically before restore.\n\n"
            "Do you wish to proceed?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select Backup Database to Restore",
            "",
            "SQLite Database (*.db);;All Files (*.*)",
        )
        if filepath:
            try:
                self.ledger_service.db.restore_database(Path(filepath))
                QMessageBox.information(
                    self,
                    "Restore Successful",
                    "Database successfully restored from backup.\nAll balances and ledger records have been updated.",
                )
                self.refresh()
                self.data_changed.emit()
            except Exception as e:
                QMessageBox.critical(self, "Restore Failed", f"Failed to restore database:\n{str(e)}")

