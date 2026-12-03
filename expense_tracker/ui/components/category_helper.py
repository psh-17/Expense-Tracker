"""
Shared helpers and dialog for adding and refreshing real-life transaction categories
across views and dialogs.
"""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from expense_tracker.services.ledger_service import LedgerService


def reload_category_combo(
    combo: QComboBox,
    categories: List[str],
    preferred: Optional[str] = None,
    include_all: bool = False,
) -> None:
    """Repopulate a category QComboBox cleanly while preserving or applying selection."""
    target = preferred if preferred is not None else combo.currentText()
    items = (["All"] + categories) if include_all else list(categories)

    combo.blockSignals(True)
    combo.clear()
    combo.addItems(items)
    if target:
        idx = combo.findText(target, Qt.MatchFixedString)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif not include_all:
            combo.addItem(target)
            combo.setCurrentText(target)
    combo.blockSignals(False)


class AddCategoryDialog(QDialog):
    """Themed modal dialog for creating a new custom category."""

    def __init__(self, ledger_service: LedgerService, parent=None):
        super().__init__(parent)
        self.ledger_service = ledger_service
        self.created_category: Optional[str] = None

        self.setWindowTitle("Add New Category")
        self.setMinimumWidth(400)
        self.setModal(True)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(14)

        lbl_title = QLabel("Add New Category")
        lbl_title.setObjectName("dialogTitle")
        lbl_sub = QLabel("Create a custom category (e.g., Travel, Fitness, Pets, Gifts).")
        lbl_sub.setObjectName("dialogSub")

        layout.addWidget(lbl_title)
        layout.addWidget(lbl_sub)

        card = QFrame()
        card.setObjectName("editCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(8)

        lbl_name = QLabel("Category Name *:")
        lbl_name.setProperty("class", "dialog-label")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Travel, Subscriptions, Investments")
        self.name_input.setMaxLength(40)
        self.name_input.returnPressed.connect(self._on_add)

        card_layout.addWidget(lbl_name)
        card_layout.addWidget(self.name_input)
        layout.addWidget(card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setProperty("class", "btn-secondary")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("➕ Add Category")
        btn_save.setProperty("class", "btn-primary")
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.clicked.connect(self._on_add)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

        self.name_input.setFocus()

    def _on_add(self):
        raw_name = self.name_input.text()
        try:
            self.created_category = self.ledger_service.add_category(raw_name)
            self.accept()
        except ValueError as e:
            QMessageBox.warning(self, "Invalid Category", str(e))
            self.name_input.setFocus()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not add category:\n{str(e)}")


def prompt_and_add_category(
    parent,
    ledger_service: LedgerService,
    category_combo: QComboBox,
) -> Optional[str]:
    """Open AddCategoryDialog, persist new category, and select it in category_combo."""
    dlg = AddCategoryDialog(ledger_service, parent=parent)
    if dlg.exec() and dlg.created_category:
        reload_category_combo(
            category_combo,
            ledger_service.get_categories(),
            preferred=dlg.created_category,
        )
        return dlg.created_category
    return None

