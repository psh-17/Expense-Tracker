"""
View and form for Adding and Editing transactions with live validation
and impact preview.
"""

from datetime import date, datetime
from typing import Optional

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from expense_tracker.config import (
    DEFAULT_CATEGORY,
    DEFAULT_PAYMENT_SOURCE,
    DEFAULT_PAYMENT_TYPE,
    PAYMENT_SOURCES,
    PAYMENT_TYPES,
    SOURCE_CASH,
)
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.category_helper import prompt_and_add_category, reload_category_combo
from expense_tracker.ui.components.formatters import format_currency


class AddTransactionView(QWidget):
    """
    Form to Add or Edit transactions.
    Supports editing existing transactions via load_transaction().
    """

    transaction_saved = Signal(int)  # Emits transaction ID on success
    categories_changed = Signal()  # Emits when a new custom category is added
    navigate_to = Signal(str)

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self.editing_tx_id: Optional[int] = None
        self._is_first_transaction: bool = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(20)

        # Title & Subtitle
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        self.form_title = QLabel("Add New Transaction")
        self.form_title.setProperty("class", "page-title")
        self.form_subtitle = QLabel("Record income (Credit) or an expense (Debit) with payment type and category.")
        self.form_subtitle.setProperty("class", "page-subtitle")

        title_box.addWidget(self.form_title)
        title_box.addWidget(self.form_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        self.btn_cancel_edit = QPushButton("Cancel Edit")
        self.btn_cancel_edit.setProperty("class", "btn-secondary")
        self.btn_cancel_edit.hide()
        self.btn_cancel_edit.clicked.connect(self.reset_form)
        header_layout.addWidget(self.btn_cancel_edit)

        main_layout.addLayout(header_layout)

        # Form Container Card
        card = QFrame()
        card.setProperty("class", "stat-card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(18)

        grid = QGridLayout()
        grid.setSpacing(16)
        grid.setColumnStretch(1, 1)

        def _form_label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setProperty("class", "dialog-label")
            return lbl

        # 1. S.No (Auto-generated)
        lbl_sno = _form_label("S.No (Auto-Generated):")
        self.val_sno = QLabel("Auto (Next in sequence)")
        self.val_sno.setProperty("class", "page-subtitle")
        self.val_sno.setStyleSheet("font-weight: 600; padding: 6px 0;")
        grid.addWidget(lbl_sno, 0, 0)
        grid.addWidget(self.val_sno, 0, 1)

        # 2. Date Picker
        lbl_date = _form_label("Date *:")
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())
        grid.addWidget(lbl_date, 1, 0)
        grid.addWidget(self.date_edit, 1, 1)

        # 3. Transaction Type (Credit / Debit)
        lbl_type = _form_label("Type (Credit / Debit) *:")
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Debit", "Credit"])
        self.type_combo.currentTextChanged.connect(self._on_type_changed)
        grid.addWidget(lbl_type, 2, 0)
        grid.addWidget(self.type_combo, 2, 1)

        # 4. Amount (Numeric input)
        lbl_amount = _form_label("Amount (₹) *:")
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setRange(0.01, 999999999.99)
        self.amount_input.setDecimals(2)
        self.amount_input.setPrefix("₹ ")
        self.amount_input.setValue(0.0)
        self.amount_input.valueChanged.connect(self._update_preview)
        grid.addWidget(lbl_amount, 3, 0)
        grid.addWidget(self.amount_input, 3, 1)

        # 5. Purpose (Text input)
        lbl_purpose = _form_label("Purpose / Description *:")
        self.purpose_input = QLineEdit()
        self.purpose_input.setPlaceholderText("e.g., Grocery Shopping, Monthly Salary, Electricity Bill, Dining")
        grid.addWidget(lbl_purpose, 4, 0)
        grid.addWidget(self.purpose_input, 4, 1)

        # Quick Purpose Suggestions
        self.suggestions_layout = QHBoxLayout()
        self.suggestions_layout.setSpacing(6)
        lbl_quick = QLabel("Quick tags:")
        lbl_quick.setProperty("class", "stat-sub")
        lbl_quick.setStyleSheet("font-weight: 600;")
        self.suggestions_layout.addWidget(lbl_quick)
        quick_tags = [
            ("Food", "Food"),
            ("Groceries", "Groceries"),
            ("Banking", "Banking"),
            ("Entertainment", "Entertainment"),
            ("Utilities", "Utilities"),
            ("Transport", "Transport"),
            ("Healthcare", "Healthcare"),
            ("Shopping", "Shopping"),
            ("Salary", "Salary & Income"),
        ]
        for tag, cat in quick_tags:
            tag_btn = QPushButton(tag)
            tag_btn.setProperty("class", "btn-tag-pill")
            tag_btn.setCursor(Qt.PointingHandCursor)
            tag_btn.clicked.connect(lambda checked=False, t=tag, c=cat: self._apply_quick_tag(t, c))
            self.suggestions_layout.addWidget(tag_btn)
        self.suggestions_layout.addStretch()
        grid.addLayout(self.suggestions_layout, 5, 1)

        # 6. Type of Payment (Personal / Family / Grandparent's Family)
        lbl_pay_type = _form_label("Type of Payment *:")
        self.payment_type_combo = QComboBox()
        self.payment_type_combo.addItems(PAYMENT_TYPES)
        grid.addWidget(lbl_pay_type, 6, 0)
        grid.addWidget(self.payment_type_combo, 6, 1)

        # 7. Category (Food / Banking / Entertainment / etc. + Add New)
        lbl_cat = _form_label("Category *:")
        cat_row = QHBoxLayout()
        cat_row.setSpacing(8)
        self.category_combo = QComboBox()
        reload_category_combo(self.category_combo, self.ledger_service.get_categories(), preferred=DEFAULT_CATEGORY)
        self.btn_add_category = QPushButton("➕ Add Category")
        self.btn_add_category.setProperty("class", "btn-secondary")
        self.btn_add_category.setCursor(Qt.PointingHandCursor)
        self.btn_add_category.setToolTip("Create a new custom category")
        self.btn_add_category.clicked.connect(self._on_add_category_clicked)
        cat_row.addWidget(self.category_combo, stretch=1)
        cat_row.addWidget(self.btn_add_category)
        grid.addWidget(lbl_cat, 7, 0)
        grid.addLayout(cat_row, 7, 1)

        # 7b. Account / Cash Source
        lbl_source = _form_label("Account / Cash *:")
        self.source_combo = QComboBox()
        self.source_combo.addItems(PAYMENT_SOURCES)
        self.source_combo.setCurrentText(DEFAULT_PAYMENT_SOURCE)
        self.source_combo.currentTextChanged.connect(self._on_source_changed)
        grid.addWidget(lbl_source, 8, 0)
        grid.addWidget(self.source_combo, 8, 1)

        # 8. Previous Balance (shown when storing the very first transaction)
        self.lbl_prev_balance = _form_label("Previous Balance (Initial) (₹):")
        self.prev_balance_input = QDoubleSpinBox()
        self.prev_balance_input.setRange(-999999999.99, 999999999.99)
        self.prev_balance_input.setDecimals(2)
        self.prev_balance_input.setPrefix("₹ ")
        self.prev_balance_input.setToolTip(
            "Sets the app's Initial Balance to the previous balance of your first stored transaction."
        )
        self.prev_balance_input.valueChanged.connect(self._update_preview)
        grid.addWidget(self.lbl_prev_balance, 9, 0)
        grid.addWidget(self.prev_balance_input, 9, 1)
        self.lbl_prev_balance.hide()
        self.prev_balance_input.hide()

        card_layout.addLayout(grid)

        # Live Balance Impact Preview Box
        self.preview_box = QFrame()
        self.preview_box.setObjectName("previewBox")
        preview_layout = QHBoxLayout(self.preview_box)
        self.preview_label = QLabel("Balance Impact: Current Net Balance is ₹0.00")
        self.preview_label.setObjectName("previewLabel")
        preview_layout.addWidget(self.preview_label)
        card_layout.addWidget(self.preview_box)

        # Form Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.btn_submit = QPushButton("💾 Save Transaction")
        self.btn_submit.setProperty("class", "btn-primary")
        self.btn_submit.setFixedHeight(40)
        self.btn_submit.clicked.connect(self._on_submit)

        self.btn_clear = QPushButton("Reset Form")
        self.btn_clear.setProperty("class", "btn-secondary")
        self.btn_clear.setFixedHeight(40)
        self.btn_clear.clicked.connect(self.reset_form)

        btn_layout.addWidget(self.btn_submit)
        btn_layout.addWidget(self.btn_clear)
        btn_layout.addStretch()

        card_layout.addLayout(btn_layout)
        main_layout.addWidget(card)
        main_layout.addStretch()

    def _on_add_category_clicked(self):
        new_cat = prompt_and_add_category(self, self.ledger_service, self.category_combo)
        if new_cat:
            self.categories_changed.emit()

    def _apply_quick_tag(self, purpose_text: str, category_name: str):
        self.purpose_input.setText(purpose_text)
        idx = self.category_combo.findText(category_name)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)

    def _on_type_changed(self, text: str):
        self.type_combo.setProperty("txType", "credit" if text == "Credit" else "debit")
        self.type_combo.style().unpolish(self.type_combo)
        self.type_combo.style().polish(self.type_combo)
        self._update_preview()

    def _on_source_changed(self, source_text: str):
        if not self.editing_tx_id:
            self._sync_first_tx_balance_state()
        self._update_preview()

    def _sync_first_tx_balance_state(self):
        source = self.source_combo.currentText()
        ledger, _ = self.ledger_service.calculate_ledger(source=source)
        next_sno = len(ledger) + 1
        self._is_first_transaction = len(ledger) == 0
        if self._is_first_transaction:
            settings = self.ledger_service.get_settings()
            init_bal = settings.cash_initial_balance if source == SOURCE_CASH else settings.initial_balance
            self.prev_balance_input.blockSignals(True)
            self.prev_balance_input.setValue(init_bal)
            self.prev_balance_input.blockSignals(False)
            self.lbl_prev_balance.show()
            self.prev_balance_input.show()
        else:
            self.lbl_prev_balance.hide()
            self.prev_balance_input.hide()
        self.val_sno.setText(f"#{next_sno} ({source} sequence)")

    def _update_preview(self):
        amt = self.amount_input.value()
        is_credit = self.type_combo.currentText() == "Credit"
        source = self.source_combo.currentText()
        if self._is_first_transaction and not self.editing_tx_id:
            current_bal = self.prev_balance_input.value()
        else:
            _, current_bal = self.ledger_service.calculate_ledger(source=source)

        if self.editing_tx_id:
            self.preview_label.setText(
                f"Editing existing record. System will dynamically recalculate subsequent balances."
            )
            return

        if amt <= 0:
            self.preview_label.setText(
                f"Current Net Balance: {format_currency(current_bal)} | Enter an amount to preview impact."
            )
        else:
            est_balance = current_bal + amt if is_credit else current_bal - amt
            action = f"+ {format_currency(amt)}" if is_credit else f"- {format_currency(amt)}"
            color = "#16A34A" if est_balance >= 0 else "#DC2626"
            self.preview_label.setText(
                f"Current: {format_currency(current_bal)}  {action}  ➔  "
                f"Estimated New Balance: <b style='color:{color};'>{format_currency(est_balance)}</b>"
            )

    def load_transaction(self, tx_id: int):
        """Populate the form with an existing transaction for editing."""
        tx = self.ledger_service.get_transaction(tx_id)
        if not tx:
            QMessageBox.warning(self, "Error", "Transaction could not be found.")
            return

        self.editing_tx_id = tx.transaction_id
        self._is_first_transaction = False
        self.lbl_prev_balance.hide()
        self.prev_balance_input.hide()
        self.form_title.setText(f"Edit Transaction #{tx.transaction_id}")
        self.form_subtitle.setText("Update details below. All dependent balances will recalculate automatically.")
        self.btn_submit.setText("💾 Update Transaction")
        self.btn_cancel_edit.show()

        # Set values
        qdate = QDate.fromString(tx.transaction_date, "yyyy-MM-dd")
        if qdate.isValid():
            self.date_edit.setDate(qdate)

        idx_type = self.type_combo.findText(tx.transaction_type)
        if idx_type >= 0:
            self.type_combo.setCurrentIndex(idx_type)

        self.amount_input.setValue(tx.amount)
        self.purpose_input.setText(tx.purpose)

        idx_pay = self.payment_type_combo.findText(tx.payment_type)
        if idx_pay >= 0:
            self.payment_type_combo.setCurrentIndex(idx_pay)

        idx_src = self.source_combo.findText(tx.source or DEFAULT_PAYMENT_SOURCE)
        if idx_src >= 0:
            self.source_combo.setCurrentIndex(idx_src)

        reload_category_combo(self.category_combo, self.ledger_service.get_categories(), preferred=tx.category)

        self.val_sno.setText(f"Editing Record #{tx.transaction_id}")
        self._on_type_changed(self.type_combo.currentText())

    def reset_form(self, source: Optional[str] = None):
        """Reset form fields to defaults for a new entry."""
        self.editing_tx_id = None
        self.form_title.setText("Add New Transaction")
        self.form_subtitle.setText("Record income (Credit) or an expense (Debit) with payment type and category.")
        self.btn_submit.setText("💾 Save Transaction")
        self.btn_cancel_edit.hide()

        self.date_edit.setDate(QDate.currentDate())
        self.type_combo.setCurrentText("Debit")
        self.amount_input.setValue(0.0)
        self.purpose_input.clear()
        self.payment_type_combo.setCurrentText(DEFAULT_PAYMENT_TYPE)
        if source in PAYMENT_SOURCES:
            self.source_combo.blockSignals(True)
            self.source_combo.setCurrentText(source)
            self.source_combo.blockSignals(False)
        else:
            self.source_combo.blockSignals(True)
            self.source_combo.setCurrentText(DEFAULT_PAYMENT_SOURCE)
            self.source_combo.blockSignals(False)
        reload_category_combo(self.category_combo, self.ledger_service.get_categories(), preferred=DEFAULT_CATEGORY)

        self._sync_first_tx_balance_state()
        self._on_type_changed("Debit")
        self._update_preview()

    def refresh(self):
        """Called when navigating to this view."""
        if not self.editing_tx_id:
            self.reset_form()
        else:
            reload_category_combo(self.category_combo, self.ledger_service.get_categories())
            self._update_preview()

    def _on_submit(self):
        """Validate input and save or update."""
        amt = self.amount_input.value()
        if amt <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter an amount greater than ₹0.00.")
            self.amount_input.setFocus()
            return

        purpose = self.purpose_input.text().strip()
        if not purpose:
            QMessageBox.warning(self, "Missing Purpose", "Please enter a purpose or description for this transaction.")
            self.purpose_input.setFocus()
            return

        tx_date = self.date_edit.date().toString("yyyy-MM-dd")
        tx_type = self.type_combo.currentText()
        payment_type = self.payment_type_combo.currentText()
        category = self.category_combo.currentText()
        tx_source = self.source_combo.currentText()

        try:
            if self.editing_tx_id:
                # Update existing transaction
                tx = Transaction(
                    transaction_id=self.editing_tx_id,
                    transaction_date=tx_date,
                    amount=round(amt, 2),
                    transaction_type=tx_type,
                    purpose=purpose,
                    payment_type=payment_type,
                    category=category,
                    source=tx_source,
                )
                self.ledger_service.update_transaction(tx)
                saved_id = self.editing_tx_id
                self.reset_form()
                QMessageBox.information(
                    self,
                    "Success",
                    f"Transaction #{saved_id} updated successfully!\nAll running balances recalculated.",
                )
            else:
                # Insert new transaction
                prev_bal_override = (
                    round(self.prev_balance_input.value(), 2)
                    if self._is_first_transaction
                    else None
                )
                tx = Transaction(
                    transaction_date=tx_date,
                    amount=round(amt, 2),
                    transaction_type=tx_type,
                    purpose=purpose,
                    payment_type=payment_type,
                    category=category,
                    source=tx_source,
                    previous_balance=prev_bal_override,
                )
                saved_id = self.ledger_service.add_transaction(tx)
                self.reset_form()
                QMessageBox.information(
                    self,
                    "Success",
                    f"Transaction #{saved_id} saved successfully!\nRunning balances updated.",
                )

            self.transaction_saved.emit(saved_id)
            self.navigate_to.emit("cash" if tx_source == SOURCE_CASH else "transactions")
        except Exception as e:
            QMessageBox.critical(self, "Database Error", f"Failed to save transaction:\n{str(e)}")

