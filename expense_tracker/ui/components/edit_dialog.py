"""
Modal dialog for in-place editing of transactions without losing view context.
"""

from typing import Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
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

from expense_tracker.config import DEFAULT_PAYMENT_SOURCE, PAYMENT_SOURCES, PAYMENT_TYPES
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.category_helper import prompt_and_add_category, reload_category_combo
from expense_tracker.ui.components.formatters import format_currency


class EditTransactionDialog(QDialog):
    """
    Sleek, modern in-place edit dialog for any transaction.
    Recalculates subsequent balances automatically upon save.
    """

    def __init__(self, tx_id: int, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.tx_id = tx_id
        self.ledger_service = ledger_service
        self.tx = self.ledger_service.get_transaction(tx_id)

        self.setWindowTitle(f"Edit Transaction #{tx_id}")
        self.resize(560, 620)
        self.setMinimumSize(520, 580)
        self.setModal(True)
        self._init_ui()

    def _init_ui(self):
        if not self.tx:
            QMessageBox.critical(self, "Error", f"Transaction #{self.tx_id} not found.")
            self.reject()
            return

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Header
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        lbl_title = QLabel(f"Edit Transaction #{self.tx.transaction_id}")
        lbl_title.setObjectName("dialogTitle")
        lbl_sub = QLabel("Update transaction details. Running balances will be recalculated automatically.")
        lbl_sub.setObjectName("dialogSub")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        layout.addLayout(title_box)

        # Form Card
        card = QFrame()
        card.setObjectName("editCard")
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 20, 20, 20)
        grid.setVerticalSpacing(14)
        grid.setHorizontalSpacing(16)
        grid.setColumnStretch(1, 1)

        def _label(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setProperty("class", "dialog-label")
            return lbl

        # 1. Date
        grid.addWidget(_label("Date:"), 0, 0, Qt.AlignVCenter)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setMinimumHeight(36)
        qdate = QDate.fromString(self.tx.transaction_date, "yyyy-MM-dd")
        if qdate.isValid():
            self.date_edit.setDate(qdate)
        grid.addWidget(self.date_edit, 0, 1)

        # 2. Type
        grid.addWidget(_label("Type:"), 1, 0, Qt.AlignVCenter)
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Debit", "Credit"])
        self.type_combo.setMinimumHeight(36)
        self.type_combo.setCurrentText(self.tx.transaction_type)
        self.type_combo.currentTextChanged.connect(self._on_type_changed)
        grid.addWidget(self.type_combo, 1, 1)

        # 3. Amount
        grid.addWidget(_label("Amount (₹):"), 2, 0, Qt.AlignVCenter)
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setRange(0.01, 999999999.99)
        self.amount_input.setDecimals(2)
        self.amount_input.setPrefix("₹ ")
        self.amount_input.setMinimumHeight(36)
        self.amount_input.setValue(self.tx.amount)
        grid.addWidget(self.amount_input, 2, 1)

        # 4. Purpose
        grid.addWidget(_label("Purpose:"), 3, 0, Qt.AlignVCenter)
        self.purpose_input = QLineEdit()
        self.purpose_input.setMinimumHeight(36)
        self.purpose_input.setText(self.tx.purpose)
        grid.addWidget(self.purpose_input, 3, 1)

        # Quick tags rows
        tags_container = QWidget()
        tags_vbox = QVBoxLayout(tags_container)
        tags_vbox.setContentsMargins(0, 2, 0, 2)
        tags_vbox.setSpacing(6)

        tags_row1 = QHBoxLayout()
        tags_row1.setSpacing(6)
        for tag, cat in [("Food", "Food"), ("Groceries", "Groceries"), ("Banking", "Banking"), ("Entertainment", "Entertainment")]:
            tag_btn = QPushButton(tag)
            tag_btn.setProperty("class", "btn-tag-pill")
            tag_btn.setCursor(Qt.PointingHandCursor)
            tag_btn.clicked.connect(lambda checked=False, t=tag, c=cat: self._apply_quick_tag(t, c))
            tags_row1.addWidget(tag_btn)
        tags_row1.addStretch()

        tags_row2 = QHBoxLayout()
        tags_row2.setSpacing(6)
        for tag, cat in [("Utilities", "Utilities"), ("Transport", "Transport"), ("Healthcare", "Healthcare"), ("Shopping", "Shopping")]:
            tag_btn = QPushButton(tag)
            tag_btn.setProperty("class", "btn-tag-pill")
            tag_btn.setCursor(Qt.PointingHandCursor)
            tag_btn.clicked.connect(lambda checked=False, t=tag, c=cat: self._apply_quick_tag(t, c))
            tags_row2.addWidget(tag_btn)
        tags_row2.addStretch()

        tags_vbox.addLayout(tags_row1)
        tags_vbox.addLayout(tags_row2)

        grid.addWidget(_label("Quick Tags:"), 4, 0, Qt.AlignTop)
        grid.addWidget(tags_container, 4, 1)

        # 5. Type of Payment (Personal / Family / Grandparent's Family)
        grid.addWidget(_label("Type of Payment:"), 5, 0, Qt.AlignVCenter)
        self.payment_type_combo = QComboBox()
        self.payment_type_combo.addItems(PAYMENT_TYPES)
        self.payment_type_combo.setMinimumHeight(36)
        self.payment_type_combo.setCurrentText(self.tx.payment_type)
        grid.addWidget(self.payment_type_combo, 5, 1)

        # 6. Category (Food / Banking / Entertainment / etc. + Add New)
        grid.addWidget(_label("Category:"), 6, 0, Qt.AlignVCenter)
        cat_row = QHBoxLayout()
        cat_row.setSpacing(8)
        self.category_combo = QComboBox()
        self.category_combo.setMinimumHeight(36)
        reload_category_combo(self.category_combo, self.ledger_service.get_categories(), preferred=self.tx.category)
        self.btn_add_category = QPushButton("➕ Add")
        self.btn_add_category.setProperty("class", "btn-secondary")
        self.btn_add_category.setMinimumHeight(36)
        self.btn_add_category.setCursor(Qt.PointingHandCursor)
        self.btn_add_category.setToolTip("Add a new custom category")
        self.btn_add_category.clicked.connect(lambda: prompt_and_add_category(self, self.ledger_service, self.category_combo))
        cat_row.addWidget(self.category_combo, stretch=1)
        cat_row.addWidget(self.btn_add_category)
        grid.addLayout(cat_row, 6, 1)

        # 7. Account / Cash Source
        grid.addWidget(_label("Account / Cash:"), 7, 0, Qt.AlignVCenter)
        self.source_combo = QComboBox()
        self.source_combo.addItems(PAYMENT_SOURCES)
        self.source_combo.setMinimumHeight(36)
        self.source_combo.setCurrentText(self.tx.source or DEFAULT_PAYMENT_SOURCE)
        grid.addWidget(self.source_combo, 7, 1)

        layout.addWidget(card)
        self._on_type_changed(self.type_combo.currentText())

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.btn_save = QPushButton("💾 Save Changes")
        self.btn_save.setProperty("class", "btn-primary")
        self.btn_save.setMinimumHeight(38)
        self.btn_save.setMinimumWidth(130)
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.clicked.connect(self._on_save)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setProperty("class", "btn-secondary")
        self.btn_cancel.setMinimumHeight(38)
        self.btn_cancel.setMinimumWidth(90)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addWidget(self.btn_save)

        layout.addLayout(btn_layout)

    def _apply_quick_tag(self, purpose_text: str, category_name: str):
        self.purpose_input.setText(purpose_text)
        idx = self.category_combo.findText(category_name)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)

    def _on_type_changed(self, text: str):
        self.type_combo.setProperty("txType", "credit" if text == "Credit" else "debit")
        self.type_combo.style().unpolish(self.type_combo)
        self.type_combo.style().polish(self.type_combo)

    def _on_save(self):
        amt = self.amount_input.value()
        if amt <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter an amount greater than ₹0.00.")
            return

        purpose = self.purpose_input.text().strip()
        if not purpose:
            QMessageBox.warning(self, "Missing Purpose", "Please enter a purpose or description.")
            return

        try:
            updated_tx = Transaction(
                transaction_id=self.tx_id,
                transaction_date=self.date_edit.date().toString("yyyy-MM-dd"),
                amount=round(amt, 2),
                transaction_type=self.type_combo.currentText(),
                purpose=purpose,
                payment_type=self.payment_type_combo.currentText(),
                category=self.category_combo.currentText(),
                source=self.source_combo.currentText(),
                value_date=self.tx.value_date,
                reference_number=self.tx.reference_number,
            )
            self.ledger_service.update_transaction(updated_tx)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Failed to update transaction:\n{str(e)}")

