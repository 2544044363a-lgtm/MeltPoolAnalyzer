"""Rolling trend chart — displays Area, Width, and Stability over time."""

from __future__ import annotations

from collections import deque

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QPainterPath,
)
from PyQt6.QtWidgets import QWidget

from src.ui.theme import (
    COLOR_BG,
    COLOR_BORDER,
    COLOR_GRID,
    COLOR_CHART_AREA,
    COLOR_CHART_WIDTH,
    COLOR_CHART_STABILITY,
    COLOR_TEXT_SECONDARY,
    FONT_MONOSPACE,
    FONT_SIZE_XS,
    FONT_SIZE_BODY,
    CHART_HEIGHT,
    CHART_BUFFER_SIZE,
    WINDOW_WIDTH,
)


class ChartPanel(QWidget):
    """Rolling 3-curve trend chart with 100-frame FIFO buffer.

    Curves:
      - Area      (green #00FF88)
      - Width     (blue  #2979FF)
      - Stability (yellow #FFD600)
    """

    def __init__(self, buffer_size: int = CHART_BUFFER_SIZE, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._buffer_size = buffer_size
        self.setFixedHeight(CHART_HEIGHT)
        self.setMinimumWidth(WINDOW_WIDTH)
        self.setStyleSheet(f"""
            ChartPanel {{
                background-color: {COLOR_BG};
                border-top: 1px solid {COLOR_BORDER};
                border-bottom: 1px solid {COLOR_BORDER};
            }}
        """)

        # Data buffers
        self._area_data: deque[float] = deque(maxlen=buffer_size)
        self._width_data: deque[float] = deque(maxlen=buffer_size)
        self._stability_data: deque[float] = deque(maxlen=buffer_size)

        # Auto-scaling min/max per curve
        self._area_range = (0.0, 10000.0)
        self._width_range = (0.0, 500.0)
        self._stability_range = (0.0, 1.0)

        # Legend labels
        self._area_label = "AREA"
        self._width_label = "WIDTH"
        self._stability_label = "STAB"

    # ------------------------------------------------------------------
    def push_data(self, area: float, width: float, stability: float) -> None:
        """Append one sample to all three curves."""
        self._area_data.append(area)
        self._width_data.append(width)
        self._stability_data.append(max(0.0, min(1.0, stability)))
        self._update_ranges()
        self.update()

    def clear(self) -> None:
        """Reset all buffers."""
        self._area_data.clear()
        self._width_data.clear()
        self._stability_data.clear()
        self.update()

    # ------------------------------------------------------------------
    def _update_ranges(self) -> None:
        """Expand auto-scale ranges to include current data."""
        if self._area_data:
            mn, mx = min(self._area_data), max(self._area_data)
            pad = max(1.0, (mx - mn) * 0.10)
            self._area_range = (mn - pad, mx + pad)

        if self._width_data:
            mn, mx = min(self._width_data), max(self._width_data)
            pad = max(1.0, (mx - mn) * 0.10)
            self._width_range = (mn - pad, mx + pad)

        # Stability is always 0–1
        self._stability_range = (-0.02, 1.02)

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Margins
        ml, mr, mt, mb = 55, 20, 8, 20
        plot_w = w - ml - mr
        plot_h = h - mt - mb

        # --- Grid ----------------------------------------------------------
        grid_pen = QPen(QColor(COLOR_GRID), 1, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        n_grid = 4
        for i in range(n_grid + 1):
            y = mt + plot_h * i / n_grid
            painter.drawLine(int(ml), int(y), int(ml + plot_w), int(y))
            x = ml + plot_w * i / n_grid
            painter.drawLine(int(x), int(mt), int(x), int(mt + plot_h))

        # --- Draw curves (with glow) ---------------------------------------
        # Clip curves to the plot area so they are hidden at the Y-axis
        # and other boundaries rather than bleeding outside.
        painter.save()
        painter.setClipRect(QRectF(ml, mt, plot_w, plot_h))
        curves = [
            (self._area_data, self._area_range, COLOR_CHART_AREA, self._area_label),
            (self._width_data, self._width_range, COLOR_CHART_WIDTH, self._width_label),
            (self._stability_data, self._stability_range, COLOR_CHART_STABILITY, self._stability_label),
        ]

        for buf, (rmin, rmax), color_hex, label in curves:
            if len(buf) < 2:
                continue
            self._draw_curve(painter, buf, rmin, rmax, color_hex, ml, mt, plot_w, plot_h)
            self._draw_legend_item(painter, buf, rmin, rmax, color_hex, label, ml, mr, mt, plot_w, plot_h)
        painter.restore()

        painter.end()

    def _draw_curve(
        self,
        painter: QPainter,
        buf: deque[float],
        rmin: float,
        rmax: float,
        color_hex: str,
        ml: float,
        mt: float,
        plot_w: float,
        plot_h: float,
    ) -> None:
        """Draw one curve with a glow + main line."""
        rng = rmax - rmin
        if rng <= 0:
            rng = 1.0

        n = len(buf)
        pts: list[QPointF] = []
        for i, val in enumerate(buf):
            x = ml + plot_w * i / (self._buffer_size - 1) if self._buffer_size > 1 else ml + plot_w / 2
            y = mt + plot_h * (1.0 - (val - rmin) / rng)
            pts.append(QPointF(x, y))

        # Glow (wider, semi-transparent)
        glow_color = QColor(color_hex)
        glow_color.setAlpha(60)
        glow_pen = QPen(glow_color, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(glow_pen)
        glow_path = QPainterPath()
        glow_path.moveTo(pts[0])
        for p in pts[1:]:
            glow_path.lineTo(p)
        painter.drawPath(glow_path)

        # Main line
        main_pen = QPen(QColor(color_hex), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(main_pen)
        path = QPainterPath()
        path.moveTo(pts[0])
        for p in pts[1:]:
            path.lineTo(p)
        painter.drawPath(path)

    def _draw_legend_item(
        self,
        painter: QPainter,
        buf: deque[float],
        rmin: float,
        rmax: float,
        color_hex: str,
        label: str,
        ml: float,
        mr: float,
        mt: float,
        plot_w: float,
        plot_h: float,
    ) -> None:
        """Draw a small legend label at the right edge of the most recent value."""
        if not buf:
            return
        rng = rmax - rmin
        if rng <= 0:
            rng = 1.0
        val = buf[-1]
        y = mt + plot_h * (1.0 - (val - rmin) / rng)

        font = QFont(FONT_MONOSPACE, FONT_SIZE_XS)
        painter.setFont(font)
        painter.setPen(QPen(QColor(color_hex)))

        text = f"{label} {val:.1f}"
        painter.drawText(int(ml + plot_w + 4), int(y + 4), text)
