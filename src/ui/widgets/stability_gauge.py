"""Half-circle stability gauge — visualizes 0.0–1.0 stability score."""

from __future__ import annotations

import math

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPainterPath,
)
from PyQt6.QtWidgets import QVBoxLayout, QWidget

from src.ui.theme import (
    COLOR_SURFACE_CARD,
    COLOR_BORDER_CARD,
    COLOR_GAUGE_GREEN,
    COLOR_GAUGE_YELLOW,
    COLOR_GAUGE_RED,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    FONT_SYSTEM,
    FONT_SIZE_XS,
    FONT_SIZE_XXL,
    CARD_HEIGHT,
)


class StabilityGauge(QWidget):
    """Half-circle (180°) gauge displaying stability index 0.0 – 1.0.

    Color zones:
      - 0.80 – 1.00 : green
      - 0.50 – 0.80 : yellow
      - 0.00 – 0.50 : red

    A needle points to the current value.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value: float = 0.0
        self.setFixedHeight(CARD_HEIGHT)
        self.setStyleSheet(f"""
            StabilityGauge {{
                background-color: {COLOR_SURFACE_CARD};
                border: 1px solid {COLOR_BORDER_CARD};
                border-radius: 6px;
            }}
        """)
        self.setMinimumHeight(180)

    # ------------------------------------------------------------------
    def set_value(self, value: float) -> None:
        """Set the stability value (clamped 0.0 – 1.0)."""
        self._value = max(0.0, min(1.0, value))
        self.update()

    def value(self) -> float:
        return self._value

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Geometry
        cx = w / 2.0
        cy = h - 10  # center is near the bottom
        outer_r = min(w, h) * 0.55
        inner_r = outer_r * 0.72
        needle_len = outer_r * 1.05

        # --- Color zone arcs -----------------------------------------------
        # Red zone:   0.00 → 0.50  (angle: 180° → 90°)
        # Yellow zone: 0.50 → 0.80  (angle: 90° → 36°)
        # Green zone:  0.80 → 1.00  (angle: 36° → 0°)
        # Angles are in degrees, 0 = right, measured counter-clockwise.
        # We map value 0→180°, value 1→0°.
        def val_to_deg(v: float) -> float:
            return 180.0 - v * 180.0

        arc_rect = QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)
        # 1 degree = 16 Qt angle units
        arc_start = int(180 * 16)  # left
        arc_span = int(-180 * 16)  # clockwise to right

        # Draw zone arcs (paint in order: green on top)
        zone_defs = [
            (0.00, 0.50, COLOR_GAUGE_RED),
            (0.50, 0.80, COLOR_GAUGE_YELLOW),
            (0.80, 1.00, COLOR_GAUGE_GREEN),
        ]

        pen_width = max(3.0, outer_r - inner_r)
        for z_start, z_end, color in zone_defs:
            deg_start = val_to_deg(z_end)
            deg_span = val_to_deg(z_start) - deg_start
            pen = QPen(QColor(color), pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawArc(
                arc_rect,
                int(deg_start * 16),
                int(deg_span * 16),
            )

        # --- Tick marks ----------------------------------------------------
        painter.setPen(QPen(QColor(COLOR_TEXT_SECONDARY), 1))
        tick_font = QFont(FONT_SYSTEM, FONT_SIZE_XS)
        painter.setFont(tick_font)
        for v in [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]:
            angle_rad = math.radians(val_to_deg(v))
            # Outer edge of arc
            tx = cx + (outer_r + 12) * math.cos(angle_rad)
            ty = cy - (outer_r + 12) * math.sin(angle_rad)
            # Inner start
            ix = cx + (inner_r - 3) * math.cos(angle_rad)
            iy = cy - (inner_r - 3) * math.sin(angle_rad)
            painter.drawLine(int(ix), int(iy), int(tx - 5 * math.cos(angle_rad)), int(ty + 5 * math.sin(angle_rad)))

            # Label
            text_rect = QRectF(tx - 15, ty - 8, 30, 16)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, f"{v:.1f}")

        # --- Needle --------------------------------------------------------
        angle_rad = math.radians(val_to_deg(self._value))
        nx = cx + needle_len * math.cos(angle_rad)
        ny = cy - needle_len * math.sin(angle_rad)

        needle_pen = QPen(QColor("#FFFFFF"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(needle_pen)
        painter.drawLine(int(cx), int(cy), int(nx), int(ny))

        # Center dot
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), 5, 5)

        # --- Center value text ---------------------------------------------
        value_font = QFont(FONT_SYSTEM, FONT_SIZE_XXL)
        value_font.setBold(True)
        painter.setFont(value_font)

        # Determine color by zone
        if self._value >= 0.80:
            vcolor = COLOR_GAUGE_GREEN
        elif self._value >= 0.50:
            vcolor = COLOR_GAUGE_YELLOW
        else:
            vcolor = COLOR_GAUGE_RED

        painter.setPen(QPen(QColor(vcolor)))
        val_text = f"{self._value:.2f}"
        val_rect = QRectF(cx - 50, cy - 30, 100, 36)
        painter.drawText(val_rect, Qt.AlignmentFlag.AlignCenter, val_text)

        # Subtitle
        sub_font = QFont(FONT_SYSTEM, FONT_SIZE_XS)
        painter.setFont(sub_font)
        painter.setPen(QPen(QColor(COLOR_TEXT_SECONDARY)))
        sub_rect = QRectF(cx - 50, cy - 5, 100, 20)
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, "STABILITY")

        painter.end()
