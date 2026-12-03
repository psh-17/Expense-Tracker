"""
Reusable modern financial statistics card widget.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QHBoxLayout


class StatCard(QFrame):
    """
    Dashboard KPI summary card with title, large numeric value,
    status color styling, and subtitle/context badge.
    """

    def __init__(
        self,
        title: str,
        value: str = "₹0.00",
        subtitle: str = "",
        color_theme: str = "neutral",  # "neutral", "credit", "debit", "balance"
        is_prominent: bool = False,
        compact: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.setProperty("class", "stat-card")
        if compact:
            self.setProperty("compactCard", True)
        self.setObjectName("statCard")
        self._is_prominent = is_prominent
        self._compact = compact

        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(10, 7, 10, 7)
            layout.setSpacing(2)
        else:
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(4)

        # Header with title and icon indicator
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)

        self.title_label = QLabel(title.upper())
        self.title_label.setProperty("class", "stat-title-compact" if compact else "stat-title")
        self.title_label.setWordWrap(True)
        top_layout.addWidget(self.title_label, stretch=1)

        # Indicator dot
        dot_color = self._get_dot_color(color_theme)
        self.dot = QLabel()
        self.dot.setFixedSize(7 if compact else 8, 7 if compact else 8)
        self.dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 4px;")
        top_layout.addWidget(self.dot)

        layout.addLayout(top_layout)

        # Value label
        self.value_label = QLabel(value)
        if is_prominent:
            self.value_label.setProperty("class", "stat-value-prominent")
        elif compact:
            self.value_label.setProperty("class", "stat-value-compact")
        else:
            self.value_label.setProperty("class", "stat-value")

        self._apply_value_color(color_theme, is_prominent)
        layout.addWidget(self.value_label)

        # Subtitle
        self.sub_label = QLabel(subtitle)
        self.sub_label.setProperty("class", "stat-sub-compact" if compact else "stat-sub")
        self.sub_label.setWordWrap(True)
        if not subtitle:
            self.sub_label.hide()
        layout.addWidget(self.sub_label)

    def _get_dot_color(self, theme: str) -> str:
        if theme == "credit":
            return "#16A34A"
        elif theme == "debit":
            return "#DC2626"
        elif theme == "balance":
            return "#2563EB"
        return "#94A3B8"

    def _apply_value_color(self, theme: str, is_prominent: bool) -> None:
        if theme == "credit":
            self.value_label.setStyleSheet("color: #16A34A; font-weight: 800;")
        elif theme == "debit":
            self.value_label.setStyleSheet("color: #DC2626; font-weight: 800;")
        elif theme == "balance":
            if is_prominent:
                self.value_label.setStyleSheet("color: #1E40AF; font-weight: 900; font-size: 26px;")
            else:
                self.value_label.setStyleSheet("color: #2563EB; font-weight: 800;")

    def update_card(self, title: str = "", value: str = "", subtitle: str = "", theme: str = "") -> None:
        if title:
            self.title_label.setText(title.upper())
        self.update_value(value, subtitle, theme)

    def update_value(self, value: str, subtitle: str = "", theme: str = "") -> None:
        self.value_label.setText(value)
        if theme:
            self._apply_value_color(theme, getattr(self, "_is_prominent", False))
            dot_color = self._get_dot_color(theme)
            self.dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 4px;")
        if subtitle:
            self.sub_label.setText(subtitle)
            self.sub_label.show()
        else:
            self.sub_label.hide()

