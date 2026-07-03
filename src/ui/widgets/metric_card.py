"""Metric card — displays a single measurement value with label and unit."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from src.ui.theme import (
    COLOR_ACCENT_GREEN,
    COLOR_SURFACE_CARD,
    COLOR_BORDER_CARD,
    COLOR_TEXT_SECONDARY,
    FONT_SYSTEM,
    FONT_SIZE_SM,
    FONT_SIZE_BODY,
    FONT_SIZE_HERO,
    CARD_HEIGHT,
)


class MetricCard(QWidget):
    """A single stacked-value metric card.

    Displays a header label, a large value, and a unit label
    on a dark card background with a subtle border.
    """

    def __init__(
        self,
        title: str,
        unit: str = "px²",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._unit = unit
        self.setFixedHeight(CARD_HEIGHT)
        self.setStyleSheet(f"""
            MetricCard {{
                background-color: {COLOR_SURFACE_CARD};
                border: 1px solid {COLOR_BORDER_CARD};
                border-radius: 6px;
            }}
        """)
        self._build()
        self.set_value(0.0)

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(4)

        # Header
        self._header = QLabel(self._title.upper())
        self._header.setStyleSheet(f"""
            font-family: {FONT_SYSTEM};
            font-size: {FONT_SIZE_SM}px;
            color: {COLOR_TEXT_SECONDARY};
            font-weight: 600;
            letter-spacing: 1px;
        """)

        # Value
        self._value_label = QLabel("--")
        self._value_label.setStyleSheet(f"""
            font-family: {FONT_SYSTEM};
            font-size: {FONT_SIZE_HERO}px;
            font-weight: bold;
            color: {COLOR_ACCENT_GREEN};
        """)
        self._value_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        # Unit
        self._unit_label = QLabel(self._unit)
        self._unit_label.setStyleSheet(f"""
            font-family: {FONT_SYSTEM};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_SECONDARY};
        """)

        layout.addWidget(self._header)
        layout.addWidget(self._value_label, 1)
        layout.addWidget(self._unit_label)

    def set_value(self, value: float, unit: str | None = None) -> None:
        """Update the displayed value.

        Args:
            value: Numeric value to display (formatted to 2 decimals).
            unit: Optional unit override; uses the card's default unit if None.
        """
        if abs(value) < 1000:
            text = f"{value:.1f}"
        elif abs(value) < 1_000_000:
            text = f"{value:.0f}"
        else:
            text = f"{value:.2e}"
        self._value_label.setText(text)

        if unit is not None:
            self._unit_label.setText(unit)
