"""
Shared bulk-selection utilities and modal dialog for updating or deleting
multiple selected transactions across views.
"""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from expense_tracker.config import PAYMENT_TYPES
from expense_tracker.models.transaction import Transaction
from expense_tracker.services.ledger_service import LedgerService
from expense_tracker.ui.components.category_helper import prompt_and_add_category, reload_category_combo
from expense_tracker.ui.components.formatters import format_currency


def format_selection_summary(selected_txs: List[Transaction]) -> str:
    """Format a concise live summary of selected transactions (count, credits, debits, net)."""
    count = len(selected_txs)
    if count == 0:
        return "0 selected"

    credits = sum(t.amount for t in selected_txs if t.is_credit)
    debits = sum(t.amount for t in selected_txs if t.is_debit)
    net = credits - debits
    net_sign = "+" if net > 0 else ""

    parts = [f"{count} selected"]
    if credits > 0:
        parts.append(f"Credits: +{format_currency(credits)}")
    if debits > 0:
        parts.append(f"Debits: -{format_currency(debits)}")
    parts.append(f"Net: {net_sign}{format_currency(net)}")
    return "  |  ".join(parts)


class BulkUpdateDialog(QDialog):
    """Modal dialog to update Type of Payment and/or Category for multiple transactions."""

    def __init__(self, tx_ids: List[int], ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.tx_ids = list(tx_ids)
        self.ledger_service = ledger_service
        self.updated_count = 0

        self.setWindowTitle(f"Update {len(self.tx_ids)} Selected Transactions")
        self.setMinimumWidth(460)
        self.setModal(True)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        lbl_title = QLabel(f"Bulk Update ({len(self.tx_ids)} Transactions)")
        lbl_title.setObjectName("dialogTitle")
        lbl_sub = QLabel("Choose which fields to update across all selected transactions.")
        lbl_sub.setObjectName("dialogSub")

        layout.addWidget(lbl_title)
        layout.addWidget(lbl_sub)

        card = QFrame()
        card.setObjectName("editCard")
        grid = QGridLayout(card)
        grid.setContentsMargins(18, 18, 18, 18)
        grid.setVerticalSpacing(14)
        grid.setHorizontalSpacing(12)
        grid.setColumnStretch(1, 1)

        # Type of Payment row
        self.chk_payment_type = QCheckBox("Update Type of Payment:")
        self.chk_payment_type.setChecked(True)
        self.payment_type_combo = QComboBox()
        self.payment_type_combo.addItems(PAYMENT_TYPES)
        self.chk_payment_type.toggled.connect(self.payment_type_combo.setEnabled)

        grid.addWidget(self.chk_payment_type, 0, 0, Qt.AlignVCenter)
        grid.addWidget(self.payment_type_combo, 0, 1)

        # Category row
        self.chk_category = QCheckBox("Update Category:")
        self.chk_category.setChecked(True)
        cat_row = QHBoxLayout()
        cat_row.setSpacing(8)
        self.category_combo = QComboBox()
        reload_category_combo(self.category_combo, self.ledger_service.get_categories())
        self.btn_add_category = QPushButton("➕ Add")
        self.btn_add_category.setProperty("class", "btn-secondary")
        self.btn_add_category.setCursor(Qt.PointingHandCursor)
        self.btn_add_category.clicked.connect(
            lambda: prompt_and_add_category(self, self.ledger_service, self.category_combo)
        )
        cat_row.addWidget(self.category_combo, stretch=1)
        cat_row.addWidget(self.btn_add_category)

        self.chk_category.toggled.connect(self._toggle_category_controls)

        grid.addWidget(self.chk_category, 1, 0, Qt.AlignVCenter)
        grid.addLayout(cat_row, 1, 1)

        layout.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setProperty("class", "btn-secondary")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)

        self.btn_apply = QPushButton("💾 Apply Updates")
        self.btn_apply.setProperty("class", "btn-primary")
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.clicked.connect(self._on_apply)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(self.btn_apply)
        layout.addLayout(btn_row)

    def _toggle_category_controls(self, enabled: bool):
        self.category_combo.setEnabled(enabled)
        self.btn_add_category.setEnabled(enabled)

    def _on_apply(self):
        update_pay = self.chk_payment_type.isChecked()
        update_cat = self.chk_category.isChecked()
        if not update_pay and not update_cat:
            QMessageBox.warning(
                self,
                "Nothing Selected",
                "Please enable at least one field (Type of Payment or Category) to update.",
            )
            return

        new_pay: Optional[str] = self.payment_type_combo.currentText() if update_pay else None
        new_cat: Optional[str] = self.category_combo.currentText() if update_cat else None

        try:
            self.updated_count = self.ledger_service.update_transactions_bulk(
                self.tx_ids,
                payment_type=new_pay,
                category=new_cat,
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Bulk Update Error", f"Failed to update transactions:\n{str(e)}")


def confirm_and_delete_transactions(
    parent,
    ledger_service: LedgerService,
    selected_txs: List[Transaction],
) -> int:
    """Confirm bulk deletion of selected transactions and return number deleted."""
    tx_ids = [t.transaction_id for t in selected_txs if t.transaction_id is not None]
    if not tx_ids:
        return 0

    total_credits = sum(t.amount for t in selected_txs if t.is_credit)
    total_debits = sum(t.amount for t in selected_txs if t.is_debit)

    reply = QMessageBox.question(
        parent,
        "Confirm Bulk Delete",
        f"Are you sure you want to permanently delete {len(tx_ids)} selected transaction(s)?\n\n"
        f"• Credits: +{format_currency(total_credits)}\n"
        f"• Debits: -{format_currency(total_debits)}\n\n"
        f"⚠️ All downstream running balances will be recalculated automatically.",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return 0

    deleted = ledger_service.delete_transactions_bulk(tx_ids)
    if deleted > 0:
        QMessageBox.information(
            parent,
            "Deleted",
            f"Deleted {deleted} transaction(s) successfully.\nAll running balances have been recalculated.",
        )
    return deleted

