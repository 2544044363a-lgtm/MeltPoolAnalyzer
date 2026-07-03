"""Industrial melt-pool measurement main window.

Follows the layout defined in ``ui_pyqt5/mainwindow.ui`` and the styling in
``ui_pyqt5/theme.qss``. Implements the signal-slot contract from
``docs/pyqt5_ui_signal_contract.md`` and the display-state API from
``docs/pyqt5_ui_display_state.md``.

Architecture
------------
* ``mainwindow.ui``: Qt Designer editable layout.
* ``theme.qss``: external industrial QSS stylesheet.
* ``UiDisplayState``: single source of truth for UI updates.
* ``apply_display_state()``: pushes display state to widgets.

Integration
-----------
When a source is provided, the UI plays frames on the Qt timer and runs
detection in a background worker so slow inference does not block playback.
"""

from __future__ import annotations

import time
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock

import numpy as np
from PyQt6 import uic
from PyQt6.QtCore import QPointF, QRectF, QSize, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.data.database import Database
from src.pipeline.offline import (
    FrameProcessResult,
    OfflineDetectionPipeline,
    blend_mask_overlay,
    create_mask_rgba_overlay,
    draw_instance_annotations,
    draw_multi_pool_overlay,
    draw_overlay,
    load_pipeline_config,
)
from src.types import PoolInstance, DeviationResult, PoolGeometry
from src.ui.display_state import UiDisplayState, sample_states
from src.ui.live_view import FrameSource, UiFrame

# ---------------------------------------------------------------------------
# Paths resolved relative to this module
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_UI_PATH = _PROJECT_ROOT / "ui_pyqt5" / "mainwindow.ui"
_QSS_PATH = _PROJECT_ROOT / "ui_pyqt5" / "theme.qss"
_CHEVRON_DOWN_ICON_PATH = (_PROJECT_ROOT / "ui_pyqt5" / "icons" / "chevron-down.svg").resolve()
_ICON_DIR = _PROJECT_ROOT / "ui_pyqt5" / "icons"
_ACTION_ICON_FILES = {
    "link": "open-camera.svg",
    "play": "start-detect.svg",
    "pause": "stop-detect.svg",
    "stop": "close-camera.svg",
}

# Status lamp colors, mapped by status string.
_LAMP_COLORS: dict[str, str] = {
    "GOOD": "#008a00",
    "WARNING": "#ffe600",
    "NG": "#ff2500",
    "IDLE": "#8c959c",
}

_POOL_COLORS = {
    0: QColor("#2563eb"),  # bright blue — Pool A
    1: QColor("#ef4444"),  # red — Pool B
}


def _format_metric(
    metric_value: float | None,
    fallback_value: float,
) -> str:
    """Format UI measurement values, falling back to pixels when uncalibrated."""
    if metric_value is None:
        return f"{fallback_value:.2f}"
    return f"{metric_value:.3f}"


def _format_point(point: tuple[float, float] | None) -> str:
    if point is None:
        return "--"
    return f"({point[0]:.1f}, {point[1]:.1f})"


def _format_signed_deviation(deviation: DeviationResult) -> str:
    if deviation.signed_deviation_mm is None:
        return f"{deviation.signed_deviation_px:.2f}px"
    return f"{deviation.signed_deviation_mm:.3f}mm"


def _format_time_label(seconds: float) -> str:
    """Format video timestamp for X-axis labels.

    - < 60s:      e.g. "30s", "5.2s"
    - 60s ~ 60min: e.g. "1m30s", "5m0s"
    - >= 60min:   e.g. "1h20min20s"
    """
    if seconds < 60:
        if seconds >= 10:
            return f"{seconds:.0f}s"
        elif seconds >= 1:
            return f"{seconds:.1f}s"
        else:
            return f"{seconds:.2f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}m{secs}s"
    else:
        hours = int(seconds // 3600)
        remaining = seconds % 3600
        minutes = int(remaining // 60)
        secs = int(remaining % 60)
        return f"{hours}h{minutes}min{secs}s"


def _make_button_icon(kind: str) -> QIcon:
    """Create small monochrome action icons for top-row buttons."""
    icon_path = _ICON_DIR / _ACTION_ICON_FILES.get(kind, "")
    if icon_path.exists():
        return QIcon(str(icon_path))

    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor("#6a7076")
    pen = QPen(color, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "link":
        painter.save()
        painter.translate(8.5, 15.0)
        painter.rotate(-40)
        painter.drawRoundedRect(QRectF(-4.7, -3.0, 9.4, 6.0), 3.0, 3.0)
        painter.restore()
        painter.save()
        painter.translate(15.5, 9.0)
        painter.rotate(-40)
        painter.drawRoundedRect(QRectF(-4.7, -3.0, 9.4, 6.0), 3.0, 3.0)
        painter.restore()
        painter.drawLine(QPointF(10.4, 13.4), QPointF(13.6, 10.6))
    elif kind == "play":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawPolygon(QPolygonF([QPointF(10.0, 7.5), QPointF(10.0, 16.5), QPointF(16.5, 12.0)]))
    elif kind == "pause":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawRoundedRect(QRectF(8.8, 7.8, 2.5, 8.4), 0.8, 0.8)
        painter.drawRoundedRect(QRectF(12.7, 7.8, 2.5, 8.4), 0.8, 0.8)
    elif kind == "stop":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawRoundedRect(QRectF(8.5, 8.5, 7.0, 7.0), 1.0, 1.0)

    painter.end()
    return QIcon(pixmap)


class _TrendChart(QWidget):
    """Single trend chart with right-side current-value display.

    Layout (per the design spec):

    ┌──────────────────────────────────────────┐
    │ Title (bold)               当前值 ▾      │
    │                                          │
    │  ┌── chart area ──┐  ┌── values ──┐     │
    │  │   grid lines    │  │  15.32     │ (A) │
    │  │   ~blue curve~  │  │   9.87     │ (B) │
    │  │   ~red curve~   │  └────────────┘     │
    │  └────────────────┘                      │
    └──────────────────────────────────────────┘
    """

    _MAXLEN = 120

    def __init__(self, title: str, unit: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._unit = unit
        self._series: dict[int, deque[float]] = {
            0: deque(maxlen=self._MAXLEN),
            1: deque(maxlen=self._MAXLEN),
        }
        self._times: dict[int, deque[float]] = {
            0: deque(maxlen=self._MAXLEN),
            1: deque(maxlen=self._MAXLEN),
        }
        self._current_values: dict[int, float] = {}
        self._active_pool_count = 0
        # Per-second aggregation accumulators
        self._sec_sum: dict[int, float] = {0: 0.0, 1: 0.0}
        self._sec_count: dict[int, int] = {0: 0, 1: 0}
        self._current_sec: float | None = None
        self._flush_needed: bool = False
        # Trend detection (area chart only)
        self._show_trend: bool = False
        self._trend_label: str = ""
        self.setMinimumHeight(105)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def push_values(self, values: dict[int, float], active_pool_count: int, video_time: float) -> None:
        """Accumulate per-frame values; flush 1-second averages to deques."""
        self._active_pool_count = active_pool_count
        sec = float(int(video_time))  # floor to whole second

        # Flush previous second's averages when entering a new second
        if self._current_sec is not None and sec != self._current_sec:
            self._flush_second(self._current_sec)

        self._current_sec = sec

        for pool_id, value in values.items():
            if pool_id in self._series:
                self._sec_sum[pool_id] += float(value)
                self._sec_count[pool_id] += 1

        self._current_values = dict(values)
        self._flush_needed = True
        self.update()

    def _flush_second(self, sec: float) -> None:
        """Write 1-second averaged values into the deque buffers."""
        for pool_id in (0, 1):
            if self._sec_count[pool_id] > 0:
                avg = self._sec_sum[pool_id] / self._sec_count[pool_id]
                self._series[pool_id].append(avg)
                self._times[pool_id].append(sec)
                # Reset accumulator for next second
                self._sec_sum[pool_id] = 0.0
                self._sec_count[pool_id] = 0
        self._flush_needed = False
        self._update_trend()

    def _update_trend(self) -> None:
        """Compute melt pool area trend from per-second averages."""
        if not self._show_trend:
            return
        # Use pool-0 per-second series as the trend input
        series = self._series[0]
        if len(series) < 20:
            self._trend_label = ""
            return
        arr = np.array(series)[-20:]  # last 20 seconds only
        before = arr[:10].mean()
        after = arr[10:].mean()
        if before < 1e-6:
            self._trend_label = ""
            return
        rate = (after - before) / before
        if rate > 0.05:
            self._trend_label = "▲ 增大"
        elif rate < -0.05:
            self._trend_label = "▼ 减小"
        else:
            self._trend_label = "● 稳定"

    def flush(self) -> None:
        """Force-flush the current partial second (call on pause/stop)."""
        if self._flush_needed:
            self._flush_second(self._current_sec or 0.0)

    def clear(self) -> None:
        for series in self._series.values():
            series.clear()
        for times in self._times.values():
            times.clear()
        self._current_values.clear()
        self._active_pool_count = 0
        self._sec_sum = {0: 0.0, 1: 0.0}
        self._sec_count = {0: 0, 1: 0}
        self._current_sec = None
        self._flush_needed = False
        self._trend_label = ""
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # White background fills the widget (group box already provides
        # the outer panel frame; individual charts should be borderless).
        painter.fillRect(self.rect(), QColor("#ffffff"))

        # ── Title row ────────────────────────────────────────────────
        title_font = QFont(self.font().family(), 9)
        title_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor("#1a2028"))
        title_rect = QRectF(16, 0, w * 0.58, 20)
        painter.drawText(
            title_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._title,
        )

        # ── Trend indicator (area chart only) ──────────────────────────
        if self._show_trend and self._trend_label:
            trend_font = QFont(self.font().family(), 9)
            trend_font.setWeight(QFont.Weight.Bold)
            painter.setFont(trend_font)
            if "增大" in self._trend_label:
                painter.setPen(QColor("#ef4444"))  # red
            elif "减小" in self._trend_label:
                painter.setPen(QColor("#3b82f6"))  # blue
            else:
                painter.setPen(QColor("#22c55e"))  # green
            trend_x = int(w * 0.32)
            trend_w = 80
            painter.drawText(
                QRectF(trend_x, 0, trend_w, 20),
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter,
                self._trend_label,
            )

        # "当前值 ▾" header — small, grey, right-aligned
        header_font = QFont(self.font().family(), 8)
        painter.setFont(header_font)
        painter.setPen(QColor("#6b7280"))
        right_col_x = w - 96
        header_rect = QRectF(right_col_x, 0, 88, 20)
        painter.drawText(
            header_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            "当前值 ▾",
        )

        # Determine active pools before computing plot area
        active_ids = [
            pool_id
            for pool_id in (0, 1)
            if pool_id < self._active_pool_count
            and len(self._series[pool_id]) >= 2
        ]
        all_values = [v for pid in active_ids for v in self._series[pid]]

        # Compute Y range
        if all_values:
            vmin = min(all_values)
            vmax = max(all_values)
            pad = max(1.0, abs(vmax - vmin) * 0.12)
            vmin -= pad
            vmax += pad
            rng = vmax - vmin if vmax > vmin else 1.0
        else:
            vmin, vmax, rng = 0.0, 1.0, 1.0

        # Compute X time range from the primary active pool.
        # Video timestamp (seconds) = frame_number / fps.
        x_min_s, x_max_s = 0.0, 0.1  # fallback for empty / single-sample
        if active_ids:
            times = self._times[active_ids[0]]
            if len(times) >= 2:
                x_min_s = times[0]
                x_max_s = times[-1]
        x_rng = max(x_max_s - x_min_s, 0.1)

        # ── Chart plot area ──────────────────────────────────────────
        # Margins: left for Y tick labels, bottom for X tick labels + axis label
        plot_left = 44
        plot_right = right_col_x - 6
        plot_top = 22
        plot_bottom = h - 20
        plot = QRectF(plot_left, plot_top, plot_right - plot_left, plot_bottom - plot_top)

        if plot.width() < 40 or plot.height() < 16:
            painter.end()
            return

        # ── Grid lines (drawn before axes so they sit behind) ─────────
        # Horizontal grid lines — very faint dashed
        grid_pen = QPen(QColor("#e5e7eb"), 0.4, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        n_grid = 3
        for i in range(n_grid + 1):
            y = plot.top() + plot.height() * i / n_grid
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))

        # Vertical grid lines — even fainter
        v_grid_pen = QPen(QColor("#f0f0f0"), 0.3, Qt.PenStyle.DashLine)
        painter.setPen(v_grid_pen)
        n_v = 4
        for i in range(1, n_v):
            x = plot.left() + plot.width() * i / n_v
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))

        # ── Y-axis (left edge) — medium grey, visible ─────────────────
        axis_pen = QPen(QColor("#bcc3c9"), 1.0)
        painter.setPen(axis_pen)
        painter.drawLine(
            QPointF(plot.left(), plot.top()),
            QPointF(plot.left(), plot.bottom()),
        )

        # ── X-axis (bottom edge) ──────────────────────────────────────
        painter.drawLine(
            QPointF(plot.left(), plot.bottom()),
            QPointF(plot.right(), plot.bottom()),
        )

        # ── Y-axis ticks & labels ─────────────────────────────────────
        tick_font = QFont(self.font().family(), 7)
        painter.setFont(tick_font)
        n_y_ticks = 3  # 4 tick marks (top, 2 internal, bottom)
        painter.setPen(QColor("#9ca3af"))
        for i in range(n_y_ticks + 1):
            y = plot.top() + plot.height() * i / n_y_ticks
            val = vmax - (vmax - vmin) * i / n_y_ticks
            # tick mark
            painter.setPen(QPen(QColor("#d1d5db"), 0.8))
            painter.drawLine(QPointF(plot.left() - 4, y), QPointF(plot.left(), y))
            # value label
            painter.setPen(QColor("#9ca3af"))
            if abs(val) >= 1000:
                label = f"{val:.0f}"
            elif abs(val) >= 10:
                label = f"{val:.1f}"
            elif abs(val) >= 1:
                label = f"{val:.2f}"
            else:
                label = f"{val:.3f}"
            painter.drawText(
                QRectF(0, y - 7, plot_left - 6, 14),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

        # ── Y-axis unit label (rotated, left of tick labels) ──────────
        if self._unit:
            painter.save()
            painter.setFont(tick_font)
            painter.setPen(QColor("#9ca3af"))
            painter.translate(QPointF(4, plot.top() + plot.height() * 0.5))
            painter.rotate(-90)
            painter.drawText(
                QRectF(-30, -7, 60, 14),
                Qt.AlignmentFlag.AlignCenter,
                self._unit,
            )
            painter.restore()

        # ── X-axis ticks & labels ─────────────────────────────────────
        n_x_ticks = 4  # 5 tick marks
        for i in range(n_x_ticks + 1):
            x = plot.left() + plot.width() * i / n_x_ticks
            # tick mark
            painter.setPen(QPen(QColor("#d1d5db"), 0.8))
            painter.drawLine(QPointF(x, plot.bottom()), QPointF(x, plot.bottom() + 3))
            # time label — absolute video timestamp
            abs_s = x_min_s + x_rng * i / n_x_ticks
            label = _format_time_label(abs_s)
            painter.setPen(QColor("#9ca3af"))
            painter.drawText(
                QRectF(x - 32, plot.bottom() + 4, 64, 10),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                label,
            )

        # ── Data curves ──────────────────────────────────────────────
        # Clip curves to the plot area so they are hidden at the Y-axis
        # and other boundaries rather than bleeding outside.
        painter.save()
        painter.setClipRect(plot)
        if all_values and active_ids:
            for pool_id in active_ids:
                series = self._series[pool_id]
                times = self._times[pool_id]
                points: list[QPointF] = []
                for idx, val in enumerate(series):
                    # Map time to x coordinate (only when ≥2 samples give a valid range)
                    if len(times) >= 2 and len(times) > idx and x_rng > 0:
                        x = plot.left() + plot.width() * ((times[idx] - x_min_s) / x_rng)
                    else:
                        x = plot.left() + plot.width() * idx / max(1, len(series) - 1)
                    y = plot.bottom() - plot.height() * ((val - vmin) / rng)
                    points.append(QPointF(x, y))

                line_color = _POOL_COLORS[pool_id]
                painter.setPen(
                    QPen(
                        line_color,
                        2.3,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin,
                    )
                )
                for start, end in zip(points, points[1:]):
                    painter.drawLine(start, end)
        painter.restore()

        # ── Bottom separator line ─────────────────────────────────────
        painter.setPen(QPen(QColor("#f0f2f5"), 0.6))
        painter.drawLine(QPointF(16, h - 1), QPointF(w - 16, h - 1))

        # ── Right-side current values ─────────────────────────────────
        val_font = QFont(self.font().family(), 12)
        val_font.setWeight(QFont.Weight.Bold)
        val_y = plot_top + 2

        for pool_id in (0, 1):
            if pool_id in self._current_values and pool_id < self._active_pool_count:
                val = self._current_values[pool_id]
                color = _POOL_COLORS[pool_id]
                painter.setFont(val_font)
                painter.setPen(color)
                painter.drawText(
                    QRectF(right_col_x, val_y, 88, 22),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    f"{val:.2f}",
                )
                val_y += 26

        painter.end()


class _MultiPoolTrendPanel(QWidget):
    """Five vertically-stacked trend charts with a bottom legend bar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: #ffffff;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(0)
        self._charts: dict[str, _TrendChart] = {
            "area": _TrendChart("1. 熔池面积曲线（mm²）", "mm²"),
            "aspect": _TrendChart("2. 长宽比曲线（Length / Width）", ""),
            "offset": _TrendChart("3. 重心横向偏移曲线（mm）", "mm"),
            "area_diff": _TrendChart("4. 熔池左右面积差曲线（mm²）", "mm²"),
            "fluctuation": _TrendChart("5. 面积滑动方差曲线（最近30帧，%）", "%"),
        }
        self._charts["area"]._show_trend = True
        for chart in self._charts.values():
            layout.addWidget(chart, 1)

        # Legend bar at the bottom — centre-aligned, compact.
        # Pool B legend is hidden until dual-pool detection activates.
        legend = QWidget()
        legend.setStyleSheet("background: #ffffff;")
        legend.setFixedHeight(32)
        legend_layout = QHBoxLayout(legend)
        legend_layout.setContentsMargins(10, 4, 10, 6)
        legend_layout.setSpacing(0)
        legend_layout.addStretch(1)
        legend_layout.addWidget(self._legend_item("熔池A", _POOL_COLORS[0]))
        # Pool B group: spacer + label, toggle as one unit
        self._legend_pool_b_group = QWidget()
        self._legend_pool_b_group.setStyleSheet("background: transparent;")
        pb_layout = QHBoxLayout(self._legend_pool_b_group)
        pb_layout.setContentsMargins(0, 0, 0, 0)
        pb_layout.setSpacing(6)
        pb_layout.addSpacing(30)  # visual gap from Pool A
        pb_layout.addWidget(self._legend_item("熔池B", _POOL_COLORS[1]))
        self._legend_pool_b_group.setVisible(False)
        legend_layout.addWidget(self._legend_pool_b_group)
        legend_layout.addStretch(1)
        layout.addWidget(legend, 0)

    def push_instances(self, instances: tuple[PoolInstance, ...], video_time: float) -> None:
        active_count = len(instances)
        # Show Pool B legend only when dual-pool mode is active.
        self._legend_pool_b_group.setVisible(active_count >= 2)
        values: dict[str, dict[int, float]] = {name: {} for name in self._charts}
        for instance in instances:
            pool_id = instance.pool_id
            geo = instance.geometry
            metrics = instance.metrics
            values["area"][pool_id] = geo.area_mm2 if geo.area_mm2 is not None else geo.area_px
            values["aspect"][pool_id] = geo.aspect_ratio
            values["offset"][pool_id] = (
                metrics.centroid_offset_mm
                if metrics.centroid_offset_mm is not None
                else metrics.centroid_offset_px
            )
            values["area_diff"][pool_id] = (
                metrics.left_right_area_diff_mm2
                if metrics.left_right_area_diff_mm2 is not None
                else metrics.left_right_area_diff_px2
            )
            values["fluctuation"][pool_id] = metrics.area_fluctuation_percent
        for name, chart in self._charts.items():
            chart.push_values(values[name], active_count, video_time)

    def clear(self) -> None:
        for chart in self._charts.values():
            chart.clear()

    def flush(self) -> None:
        """Flush partial-second accumulators across all charts."""
        for chart in self._charts.values():
            chart.flush()

    @staticmethod
    def _legend_item(text: str, color: QColor) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        swatch = QFrame()
        swatch.setFixedSize(28, 3)
        swatch.setStyleSheet(
            f"background: {color.name()}; border-radius: 2px; border: none;"
        )
        label = QLabel(text)
        label.setStyleSheet(
            "font-size: 11px; font-weight: 600; color: #4a555e; background: transparent;"
        )
        layout.addWidget(swatch)
        layout.addWidget(label)
        return widget


# =========================================================================
# Public entry point
# =========================================================================


# Preferred CJK font families for Chinese Windows environments.
# Ordered by preference: UI-optimized → traditional serif → generic CJK.
_CJK_FONT_FAMILIES = [
    "Microsoft YaHei",   # 微软雅黑 — modern sans-serif, default on Chinese Windows
    "Microsoft JhengHei", # 微軟正黑體 — traditional Chinese sans-serif
    "SimHei",             # 黑体 — legacy sans-serif fallback
    "SimSun",             # 宋体 — legacy serif fallback
    "NSimSun",            # 新宋体 — monospace-ish serif
    "FangSong",           # 仿宋 — document-style
    "KaiTi",              # 楷体 — calligraphic
]


def _setup_chinese_font(app: QApplication) -> None:
    """Configure a default application font that can render CJK glyphs.

    Without this, Qt on Windows may fall back to raster fonts like
    ``Fixedsys`` which lack CJK coverage entirely, producing the
    ``CreateFontFaceFromHDC() failed`` warning and blank/mojibake text.
    """
    # Determine a supported font family on this system.
    available = {f.lower() for f in QFontDatabase.families()}
    family = next((f for f in _CJK_FONT_FAMILIES if f.lower() in available), None)

    if family is not None:
        font = QFont(family, 9)
        font.setStyleHint(QFont.StyleHint.System)
        app.setFont(font)
    else:
        # Last resort: let Qt try its own CJK fallback chain.
        font = QFont()
        font.setFamilies(_CJK_FONT_FAMILIES)
        font.setPixelSize(13)
        app.setFont(font)


def run_app(
    version: str,
    source: str | None = None,
    database_path: str = "output/database/meltpool.db",
) -> int:
    """Create the QApplication, show the main window, and enter the event loop.

    Called from ``main.py``.
    """
    app = QApplication([])
    _setup_chinese_font(app)

    mock = "--mock" in app.arguments()
    window = MeltPoolMainWindow(
        version=version,
        source=source,
        database_path=database_path,
        mock_preview=mock,
    )
    window.showMaximized()
    return app.exec()


# =========================================================================
# MainWindow
# =========================================================================


class MeltPoolMainWindow(QMainWindow):
    """Industrial melt-pool measurement window."""

    # Loads its layout from ``ui_pyqt5/mainwindow.ui`` and its theme from
    # ``ui_pyqt5/theme.qss``.


    # Emitted so main.py can react to config / calibration changes
    status_message = pyqtSignal(str)

    def __init__(
        self,
        version: str = "v1.0",
        source: str | None = None,
        database_path: str = "output/database/meltpool.db",
        mock_preview: bool = False,
    ) -> None:
        super().__init__()

        # --- Load .ui layout & QSS theme --------------------------------
        uic.loadUi(str(_UI_PATH), self)
        self._load_theme()
        self.setWindowTitle("熔池智能测量与分析系统")
        self._setup_action_button_icons()

        # --- Post-load layout tuning (stretch + size policies) -----------

        # Main area: left panel fixed, video panel stretches
        self.layoutMainArea.setStretch(0, 1)  # left panel
        self.layoutMainArea.setStretch(1, 1)  # video panel (50/50 split)

        # Left panel: measurement group fixed, spacer minimal, status group fixed
        self.layoutLeftPanel.setStretch(0, 0)  # grpMeltPoolMeasure
        self.layoutLeftPanel.setStretch(1, 0)  # spacerLeftPanel
        self.layoutLeftPanel.setStretch(2, 0)  # grpPoolStatus

        # Video panel inner layout: canvas takes all space
        self.layoutVideoPanel.setStretch(0, 1)
        self._setup_multi_pool_ui()

        # --- Programmatic menu action (directory picker) ------------------
        from PyQt6.QtGui import QAction
        self._action_open_dir = QAction("打开图片目录...", self)
        self.menuFile.insertAction(self.actionSaveResult, self._action_open_dir)

        # --- Internal state ----------------------------------------------
        self._version = version
        self._source_path = source
        self._mock_preview = mock_preview
        self._running = False
        self._frame_count = 0
        self._fps_buffer: list[float] = []
        self._last_frame_time: float | None = None
        self._last_overlay: np.ndarray | None = None  # preserved after stop for single-image review
        self._last_status: str = "IDLE"  # preserved alongside overlay so lamp matches video canvas
        self._latest_detection_mask: np.ndarray | None = None
        self._latest_detection_geometry: PoolGeometry | None = None
        self._latest_detection_deviation: DeviationResult | None = None
        self._latest_detection_instances: tuple[PoolInstance, ...] = ()
        self._latest_detection_status: str = "IDLE"
        self._latest_detection_until = 0.0
        self._cached_mask_rgba: np.ndarray | None = None
        self._capture_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="meltpool-ui-capture")
        self._inference_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="meltpool-ui-infer")
        self._capture_future: Future[None] | None = None
        self._inference_future: Future[None] | None = None
        self._export_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="meltpool-ui-export")
        self._export_future: Future[Path] | None = None
        self._latest_frame_lock = Lock()
        self._latest_frame: UiFrame | None = None
        self._latest_result_lock = Lock()
        self._latest_result: tuple[int, float, FrameProcessResult] | None = None
        self._latest_displayed_frame_number = 0
        self._last_processed_frame_number = 0
        self._source_finished = False
        self._capture_stop_event = Event()
        self._inference_stop_event = Event()
        self._detection_generation = 0

        # --- Status bar permanent widgets ---------------------------------
        self._setup_status_bar()

        # --- Business-layer objects (lazy-init) --------------------------
        self._database: Database | None = None
        if database_path:
            self._database = Database(database_path)
            self._database.initialize()
        self._pipeline: OfflineDetectionPipeline | None = None
        self._frame_source: FrameSource | None = None
        self._source_fps: float = 30.0  # cached FPS for video-time calculation

        # --- Frame timer (interval set dynamically from source FPS) --------
        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._process_next_frame)
        self._result_timer = QTimer(self)
        self._result_timer.setInterval(20)
        self._result_timer.timeout.connect(self._poll_inference_result)
        self._export_timer = QTimer(self)
        self._export_timer.setInterval(500)
        self._export_timer.timeout.connect(self._poll_export_result)

        # --- Mock preview timer ------------------------------------------
        self._mock_states = sample_states()
        self._mock_index = 0
        self._mock_timer = QTimer(self)
        self._mock_timer.setInterval(1200)
        self._mock_timer.timeout.connect(self._advance_mock_state)

        # --- Wire signals ------------------------------------------------
        self._connect_signals()

        # --- Initial display ---------------------------------------------
        self._update_status_telemetry(connection="● 就绪", fps="--", latency="--", frame="--", anomaly="—")
        self.apply_display_state(UiDisplayState())

        if mock_preview:
            self._mock_timer.start()
            self._update_status_telemetry(connection="● 模拟")
            self.statusBar.showMessage("模拟预览模式：仅用于 UI 动态检查")

        # Auto-load source if provided (don't auto-start detection)
        if source and not mock_preview:
            self._init_source(source)

    def _setup_multi_pool_ui(self) -> None:
        """Build the left trend panel and right video area per the design spec.

        Left (48 %):  QGroupBox "熔池特征曲线（实时）" containing 5 trend charts.
        Right (52 %): QGroupBox "视频检测区" with a dark 16:9 video frame, plus
                      pool-info and deviation tables below.
        """
        # ── Hide legacy left-panel widgets that were replaced ─────────
        if hasattr(self, "grpMeltPoolMeasure"):
            self.grpMeltPoolMeasure.setVisible(False)
        if hasattr(self, "grpPoolStatus"):
            self.grpPoolStatus.setVisible(False)

        # ── LEFT: White group box wrapping the 5-chart trend panel ────
        # QSS padding already provides outer spacing; keep layout margins minimal.
        self._trend_panel = _MultiPoolTrendPanel(self)
        self._grp_trend = QGroupBox("", self)
        self._grp_trend.setObjectName("grpTrendPanel")
        trend_layout_inner = QVBoxLayout(self._grp_trend)
        trend_layout_inner.setContentsMargins(2, 4, 2, 2)
        trend_layout_inner.setSpacing(0)
        trend_layout_inner.addWidget(self._trend_panel, 1)

        # Swap the legacy group boxes & spacer for the trend panel
        self._clear_layout(self.layoutLeftPanel)
        self.layoutLeftPanel.addWidget(self._grp_trend, 1)

        # ── RIGHT: White group box "视频检测区" + tables ───────────────
        self._grp_video_area = QGroupBox("", self)
        self._grp_video_area.setObjectName("grpVideoArea")
        self._grp_video_area.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        video_area_layout = QVBoxLayout(self._grp_video_area)
        video_area_layout.setContentsMargins(2, 4, 2, 2)

        # Dark 16:9 video display frame
        video_display = QFrame(self._grp_video_area)
        video_display.setObjectName("frameVideoDisplay")
        video_display.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        video_display.setMinimumSize(320, 180)
        video_display.setStyleSheet(
            "background: #0a0a0a; border-radius: 4px; border: none;"
        )
        video_inner = QVBoxLayout(video_display)
        video_inner.setContentsMargins(0, 0, 0, 0)

        # Reparent the video canvas from the legacy frameVideoPanel
        self.lblVideoCanvas.setParent(video_display)
        self.lblVideoCanvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lblVideoCanvas.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        video_inner.addWidget(self.lblVideoCanvas)

        video_area_layout.addWidget(video_display, 1)

        # Hide the old flat frame — the canvas now lives in video_display
        self.frameVideoPanel.setVisible(False)

        # Right-side container: group box + tables
        right_panel = QWidget(self)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)
        right_layout.addWidget(self._grp_video_area, 1)

        # Pool-info & deviation tables below the video
        self._multi_pool_tables = QWidget(self)
        tables_layout = QHBoxLayout(self._multi_pool_tables)
        tables_layout.setContentsMargins(0, 6, 0, 0)
        tables_layout.setSpacing(10)
        self._pool_info_table = self._make_pool_table(
            "熔池实时信息",
            ["面积", "长宽比", "重心横向偏移", "左右面积差", "面积波动率"],
        )
        self._pool_deviation_table = self._make_pool_table(
            "焊缝偏差",
            ["焊缝中心位置", "熔池中心位置", "偏差值"],
        )
        tables_layout.addWidget(self._pool_info_table, 3)
        tables_layout.addWidget(self._pool_deviation_table, 2)
        right_layout.addWidget(self._multi_pool_tables, 0)

        # Replace the legacy frameVideoPanel in layoutMainArea
        if hasattr(self.layoutMainArea, "replaceWidget"):
            self.layoutMainArea.replaceWidget(self.frameVideoPanel, right_panel)
        else:
            self.frameVideoPanel.hide()
            self.layoutMainArea.addWidget(right_panel)

        # 48 / 52 left-right split per spec
        self.layoutMainArea.setStretch(0, 48)
        self.layoutMainArea.setStretch(1, 52)

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        """Remove and hide every widget in *layout*."""
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()

    def _make_pool_table(self, title: str, rows: list[str]) -> QGroupBox:
        group = QGroupBox(title, self)
        group.setObjectName(title)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(4, 6, 4, 4)
        # Column count is 2 to support dual-pool, but column 1 (Pool B) is
        # hidden initially — only shown when a second pool instance is detected.
        table = QTableWidget(len(rows), 2, group)
        table.setObjectName(f"{title}_table")
        table.setVerticalHeaderLabels(rows)
        table.setHorizontalHeaderLabels(["熔池A", "熔池B"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        table.setMinimumHeight(120)
        table.setColumnHidden(1, True)  # Pool B hidden by default
        for row in range(len(rows)):
            for col in range(2):
                item = QTableWidgetItem("--")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, col, item)
        layout.addWidget(table)
        group._table = table  # type: ignore[attr-defined]
        return group

    # ==================================================================
    # Theme
    # ==================================================================

    def _load_theme(self) -> None:
        """Apply the external industrial QSS stylesheet."""
        if _QSS_PATH.exists():
            stylesheet = _QSS_PATH.read_text(encoding="utf-8")
            stylesheet = stylesheet.replace(
                "__CHEVRON_DOWN_SVG__",
                _CHEVRON_DOWN_ICON_PATH.as_posix(),
            )
            self.setStyleSheet(stylesheet)
        else:
            self.statusBar.showMessage(f"主题文件未找到: {_QSS_PATH}")

    def _setup_action_button_icons(self) -> None:
        """Apply compact left-side icons to the top action buttons."""
        icon_size = QSize(22, 22)
        button_icons = {
            self.btnOpenCamera: "link",
            self.btnStartDetect: "play",
            self.btnStopDetect: "pause",
            self.btnCloseCamera: "stop",
        }
        for button, icon_kind in button_icons.items():
            button.setIcon(_make_button_icon(icon_kind))
            button.setIconSize(icon_size)

    # ==================================================================
    # Status bar
    # ==================================================================

    def _setup_status_bar(self) -> None:
        """Create permanent status bar widgets for real-time telemetry.

        Layout: [CONNECTED] | FPS: -- | Latency: -- | Frame: -- | ... [version]
        """
        sb = self.statusBar
        sb.setStyleSheet(
            "QStatusBar { background: #f4f5f6; border-top: 1px solid #d0d5d9; "
            "padding: 2px 8px; font-size: 12px; }"
            "QStatusBar::item { border: none; }"
        )

        # Connection indicator (left-most permanent widget)
        self._sb_connection = QLabel("● 就绪")
        self._sb_connection.setObjectName("statusConnection")
        sb.addWidget(self._sb_connection)

        # Separator helpers
        def _sep() -> QLabel:
            lbl = QLabel("|")
            lbl.setStyleSheet("color: #c8d0d7; padding: 0 4px; font-size: 12px;")
            return lbl

        sb.addWidget(_sep())

        # FPS
        self._sb_fps = QLabel("FPS: --")
        sb.addWidget(self._sb_fps)

        sb.addWidget(_sep())

        # Latency
        self._sb_latency = QLabel("延迟: --")
        sb.addWidget(self._sb_latency)

        sb.addWidget(_sep())

        # Frame
        self._sb_frame = QLabel("帧: --")
        sb.addWidget(self._sb_frame)

        sb.addWidget(_sep())

        # Anomaly
        self._sb_anomaly = QLabel("异常: —")
        sb.addWidget(self._sb_anomaly)

        # Version (right-aligned permanent widget)
        self._sb_version = QLabel(self._version)
        self._sb_version.setStyleSheet("color: #8a939b; font-size: 11px; padding: 0 4px;")
        sb.addPermanentWidget(self._sb_version)

    def _update_status_telemetry(
        self,
        connection: str | None = None,
        fps: str | None = None,
        latency: str | None = None,
        frame: str | None = None,
        anomaly: str | None = None,
    ) -> None:
        """Update individual status bar telemetry labels (None = leave unchanged)."""
        if connection is not None:
            self._sb_connection.setText(connection)
        if fps is not None:
            self._sb_fps.setText(f"FPS: {fps}")
        if latency is not None:
            self._sb_latency.setText(f"延迟: {latency}")
        if frame is not None:
            self._sb_frame.setText(f"帧: {frame}")
        if anomaly is not None:
            self._sb_anomaly.setText(f"异常: {anomaly}")

    # ==================================================================
    # Signal wiring: buttons and menu actions to slots.
    # ==================================================================

    def _connect_signals(self) -> None:
        """Connect every control to its slot per the signal contract."""

        # --- Main buttons -----------------------------------------------
        self.btnOpenCamera.clicked.connect(self._on_open_camera)
        self.btnStartDetect.clicked.connect(self._on_start_detect)
        self.btnStopDetect.clicked.connect(self._on_stop_detect)
        self.btnCloseCamera.clicked.connect(self._on_close_camera)

        # --- Bottom buttons ---------------------------------------------
        self.btnCameraCalibration.clicked.connect(self._on_calibration)
        self.btnSaveResult.clicked.connect(self._on_save_result)

        # --- Menu actions -----------------------------------------------
        self.actionOpenSource.triggered.connect(self._on_open_camera)
        self._action_open_dir.triggered.connect(self._on_open_directory)
        self.actionSaveResult.triggered.connect(self._on_save_result)
        self.actionExit.triggered.connect(self.close)
        self.actionCameraConfig.triggered.connect(self._on_camera_config)
        self.actionCalibrationConfig.triggered.connect(self._on_calibration_config)
        self.actionRecipeConfig.triggered.connect(self._on_recipe_config)

    # ==================================================================
    # UI update API: the only method that touches widgets
    # ==================================================================

    def apply_display_state(self, state: UiDisplayState) -> None:
        """Push a ``UiDisplayState`` to every display widget.

        Business code should call THIS method instead of reaching into
        individual widgets.  This keeps the integration boundary clean.
        """
        # Status lamp
        self._set_pool_status(state.status)

        # Measurement values
        self.editWidthCurrent.setText(state.width_current)
        self.editHeightCurrent.setText(state.height_current)
        self.editAreaCurrent.setText(state.area_current)

        # (Deviation widgets removed — now shown in right-side deviation table)

        # Video canvas text fallback; real frames use show_frame().
        self.lblVideoCanvas.setText(state.video_text)

        # Status bar
        if state.status_message:
            self.statusBar.showMessage(state.status_message)

    def show_frame(self, overlay: np.ndarray) -> None:
        """Display a BGR numpy overlay on the video canvas."""
        if overlay is None or overlay.size == 0:
            return

        h, w = overlay.shape[:2]
        if overlay.ndim == 3:
            ch = overlay.shape[2]
            bytes_per_line = ch * w
            fmt = QImage.Format.Format_BGR888
        else:
            overlay = np.stack([overlay] * 3, axis=-1)
            ch = 3
            bytes_per_line = ch * w
            fmt = QImage.Format.Format_BGR888

        # Make a contiguous copy so the QImage doesn't dangle
        data = np.ascontiguousarray(overlay).data
        qt_image = QImage(data, w, h, bytes_per_line, fmt)
        pixmap = QPixmap.fromImage(qt_image)

        label_size = self.lblVideoCanvas.size()
        if label_size.width() > 0 and label_size.height() > 0:
            scaled = pixmap.scaled(
                label_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.lblVideoCanvas.setPixmap(scaled)

    def _set_pool_status(self, status: str) -> None:
        """Set the circular status lamp colour."""
        color = _LAMP_COLORS.get(status, _LAMP_COLORS["IDLE"])
        self.frameCurrentStatusLamp.setStyleSheet(
            f"background-color: {color}; border-radius: 24px; "
            f"border: 1px solid #5d676d;"
        )

    def _update_multi_pool_tables(self, instances: tuple[PoolInstance, ...]) -> None:
        """Populate the right-side pool info and status tables from instances."""
        active_count = len(instances)
        inst_by_id: dict[int, PoolInstance] = {inst.pool_id: inst for inst in instances}
        info_rows = ["area", "aspect", "offset", "area_diff", "fluctuation"]
        for row_idx, key in enumerate(info_rows):
            for col in range(2):
                item = self._pool_info_table._table.item(row_idx, col)
                if item is None:
                    continue
                inst = inst_by_id.get(col)
                if col < active_count and inst is not None:
                    geo = inst.geometry
                    metrics = inst.metrics
                    if key == "area":
                        value = geo.area_mm2 if geo.area_mm2 is not None else geo.area_px
                        item.setText(f"{value:.2f}")
                    elif key == "aspect":
                        item.setText(f"{geo.aspect_ratio:.3f}")
                    elif key == "offset":
                        value = metrics.centroid_offset_mm if metrics.centroid_offset_mm is not None else metrics.centroid_offset_px
                        item.setText(f"{value:.3f}")
                    elif key == "area_diff":
                        value = metrics.left_right_area_diff_mm2 if metrics.left_right_area_diff_mm2 is not None else metrics.left_right_area_diff_px2
                        item.setText(f"{value:.1f}")
                    elif key == "fluctuation":
                        item.setText(f"{metrics.area_fluctuation_percent:.1f}%")
                else:
                    item.setText("--")

        deviation_rows = ["weld_center", "pool_center", "deviation_value"]
        for row_idx, key in enumerate(deviation_rows):
            for col in range(2):
                table = self._pool_deviation_table._table
                item = table.item(row_idx, col)
                if item is None:
                    continue
                inst = inst_by_id.get(col)
                if col < active_count and inst is not None:
                    dev = inst.deviation
                    if key == "weld_center":
                        item.setText(_format_point(dev.weld_center) if dev else "--")
                    elif key == "pool_center":
                        item.setText(_format_point(dev.pool_center) if dev else "--")
                    elif key == "deviation_value":
                        item.setText(_format_signed_deviation(dev) if dev else "--")
                else:
                    item.setText("--")

        # Hide column B when only one pool detected
        for table_widget in (self._pool_info_table, self._pool_deviation_table):
            table_widget._table.setColumnHidden(1, active_count < 2)

    def _clear_multi_pool_tables(self) -> None:
        """Reset both pool tables to placeholder dashes (single-pool mode)."""
        for table_widget in (self._pool_info_table, self._pool_deviation_table):
            table = table_widget._table
            for row in range(table.rowCount()):
                for col in range(table.columnCount()):
                    item = table.item(row, col)
                    if item is not None:
                        item.setText("--")
            table.setColumnHidden(1, True)

    def _clear_video_canvas(self, text: str = "") -> None:
        """Clear the video canvas pixmap and optionally show placeholder text."""
        self.lblVideoCanvas.clear()
        if text:
            self.lblVideoCanvas.setText(text)

    # ==================================================================
    # Frame processing (offline detection pipeline)
    # ==================================================================


    def _process_next_frame(self) -> None:
        """UI timer tick: display the latest captured frame."""
        if not self._running:
            return

        ui_frame = self._get_latest_frame()
        if ui_frame is None:
            if self._source_finished:
                self._on_stop_detect()
                self.statusBar.showMessage("Playback finished", 5000)
            return

        if ui_frame.frame_number == self._latest_displayed_frame_number:
            if self._source_finished and self._realtime_workers_done() and not self._has_latest_result():
                self._on_stop_detect()
                self.statusBar.showMessage("Playback finished", 5000)
            return

        now = time.perf_counter()
        self._latest_displayed_frame_number = ui_frame.frame_number
        self._frame_count = max(self._frame_count, ui_frame.frame_number)

        self.show_frame(self._compose_live_overlay(ui_frame.image, now))
        if self._last_frame_time is not None:
            dt = now - self._last_frame_time
            if dt > 0:
                self._fps_buffer.append(1.0 / dt)
                if len(self._fps_buffer) > 30:
                    self._fps_buffer.pop(0)
        self._last_frame_time = now
        self._update_playback_telemetry(ui_frame.frame_number)

    def _start_realtime_workers(self) -> None:
        """Start capture and inference workers using latest-frame semantics."""
        if self._frame_source is None:
            return
        if self._pipeline is None:
            self._init_pipeline()
        self._capture_stop_event.clear()
        self._inference_stop_event.clear()
        self._source_finished = False
        self._capture_future = self._capture_executor.submit(
            self._capture_latest_frame_loop,
            self._detection_generation,
        )
        self._inference_future = self._inference_executor.submit(
            self._inference_latest_frame_loop,
            self._detection_generation,
        )

    def _capture_latest_frame_loop(self, generation: int) -> None:
        """Continuously read frames and keep only the newest one."""
        source = self._frame_source
        if source is None:
            return
        source_fps = max(float(source.native_fps), 1.0)
        self._source_fps = source_fps
        frame_interval = 1.0 / source_fps
        next_read_at = time.perf_counter()
        try:
            while not self._capture_stop_event.is_set() and generation == self._detection_generation:
                ui_frame = source.next_frame()
                if ui_frame is None:
                    self._source_finished = True
                    break
                self._set_latest_frame(ui_frame)
                next_read_at += frame_interval
                sleep_s = next_read_at - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(min(sleep_s, frame_interval))
                else:
                    next_read_at = time.perf_counter()
        except Exception as exc:
            self._source_finished = True
            self.status_message.emit(f"Capture error: {exc}")

    def _inference_latest_frame_loop(self, generation: int) -> None:
        """Process only the latest available frame, skipping stale frames."""
        last_processed = 0
        while not self._inference_stop_event.is_set() and generation == self._detection_generation:
            ui_frame = self._get_latest_frame()
            if ui_frame is None or ui_frame.frame_number == last_processed:
                if self._source_finished:
                    break
                time.sleep(0.005)
                continue

            last_processed = ui_frame.frame_number
            image = ui_frame.image.copy()
            t_start = time.perf_counter()
            try:
                if self._pipeline is None:
                    time.sleep(0.005)
                    continue
                result = self._pipeline.process_frame(image, ui_frame.frame_number)
            except Exception as exc:
                self.status_message.emit(f"Frame {ui_frame.frame_number} processing error: {exc}")
                continue

            latency_ms = (time.perf_counter() - t_start) * 1000.0
            if generation == self._detection_generation:
                self._set_latest_result(generation, latency_ms, result)

    def _set_latest_frame(self, ui_frame: UiFrame) -> None:
        with self._latest_frame_lock:
            self._latest_frame = ui_frame

    def _get_latest_frame(self) -> UiFrame | None:
        with self._latest_frame_lock:
            return self._latest_frame

    def _set_latest_result(
        self, generation: int, latency_ms: float, result: FrameProcessResult
    ) -> None:
        with self._latest_result_lock:
            self._latest_result = (generation, latency_ms, result)

    def _take_latest_result(self) -> tuple[int, float, FrameProcessResult] | None:
        with self._latest_result_lock:
            item = self._latest_result
            self._latest_result = None
            return item

    def _has_latest_result(self) -> bool:
        with self._latest_result_lock:
            return self._latest_result is not None

    def _realtime_workers_done(self) -> bool:
        capture_done = self._capture_future is None or self._capture_future.done()
        inference_done = self._inference_future is None or self._inference_future.done()
        return capture_done and inference_done

    def _poll_inference_result(self) -> None:
        """Apply the newest inference result on the Qt UI thread."""
        item = self._take_latest_result()
        if item is not None:
            generation, latency_ms, result = item
            if generation == self._detection_generation:
                self._last_processed_frame_number = result.record.frame_number
                self._apply_result(result, latency_ms)
                return

        if not self._running and self._realtime_workers_done():
            self._result_timer.stop()

    def _update_playback_telemetry(self, frame_number: int) -> None:
        """Refresh lightweight playback stats while detection runs in the background."""
        fps_str = "--"
        if self._fps_buffer:
            fps_str = f"{sum(self._fps_buffer) / len(self._fps_buffer):.1f}"
        self._update_status_telemetry(fps=fps_str, frame=f"#{frame_number}")

    def _compose_live_overlay(self, frame: np.ndarray, now: float) -> np.ndarray:
        """Overlay the latest detection result on the current playback frame.

        Uses a two-pass strategy to avoid large per-frame allocations:

        1. Alpha-blend the pre-computed RGBA mask overlay (cached, computed
           once per detection result).
        2. Draw lightweight annotations (bounding-box, label, crosshair)
           whose positions are recalculated on every frame — these cv2
           calls are cheap and do no large allocations.

        Falls back to the legacy single-mask overlay path when no cached
        RGBA overlay is available.
        """
        if now > self._latest_detection_until:
            return frame

        # ── Fast path: cached RGBA mask + annotation pass ──────────────
        if self._cached_mask_rgba is not None and self._latest_detection_instances:
            mask_shape_ok = all(
                inst.mask.shape[:2] == frame.shape[:2]
                for inst in self._latest_detection_instances
            )
            if mask_shape_ok:
                blended = blend_mask_overlay(frame, self._cached_mask_rgba)
                return draw_instance_annotations(blended, self._latest_detection_instances)

        # ── Legacy single-mask path ────────────────────────────────────
        if (
            self._latest_detection_mask is None
            or self._latest_detection_geometry is None
        ):
            return frame
        if self._latest_detection_mask.shape[:2] != frame.shape[:2]:
            return frame
        return draw_overlay(
            frame,
            self._latest_detection_mask,
            self._latest_detection_geometry,
            self._latest_detection_status,
            deviation=self._latest_detection_deviation,
        )

    def _apply_result(
        self, result: FrameProcessResult, latency_ms: float
    ) -> None:
        """Map a ``FrameProcessResult`` onto the UI widgets."""
        geo = result.geometry
        rec = result.record
        dev = rec.deviation
        instances = result.pool_instances

        # Status lamp
        status = rec.status.value  # "GOOD" | "WARNING" | "NG"
        self._last_status = status
        self._set_pool_status(status)

        # Measurement values: show calibrated metric values in the left panel
        # (legacy widgets — hidden but kept for backward-compatible contract).
        self.editWidthCurrent.setText(_format_metric(geo.width_mm, geo.width_px))
        self.editHeightCurrent.setText(_format_metric(geo.height_mm, geo.height_px))
        self.editAreaCurrent.setText(_format_metric(geo.area_mm2, geo.area_px))

        # (Deviation values moved to right-side deviation table per pool)

        # ── Multi-pool trend panel ───────────────────────────────────
        if instances:
            video_time = rec.frame_number / self._source_fps
            self._trend_panel.push_instances(instances, video_time)
            self._update_multi_pool_tables(instances)
        else:
            self._trend_panel.clear()
            self._clear_multi_pool_tables()

        # Save the latest overlay for review after stop.
        if result.overlay is not None:
            self._last_overlay = result.overlay
            if not self._running:
                self.show_frame(result.overlay)

        if result.mask is not None and geo.area_px > 0:
            self._latest_detection_mask = result.mask.copy()
            self._latest_detection_geometry = geo
            self._latest_detection_deviation = dev
            self._latest_detection_status = status
            self._latest_detection_until = time.perf_counter() + 1.0
        else:
            self._latest_detection_mask = None
            self._latest_detection_geometry = None
            self._latest_detection_deviation = None
            self._latest_detection_until = 0.0

        # Keep instances for live overlay composition.
        self._latest_detection_instances = instances
        # Pre-compute RGBA mask overlay once per detection so the
        # display loop only does a cheap alpha-blend per frame.
        if instances:
            frame_hw = instances[0].mask.shape[:2]
            self._cached_mask_rgba = create_mask_rgba_overlay(instances, frame_hw)
        else:
            self._cached_mask_rgba = None

        # Status bar telemetry
        fps_str = ""
        if self._fps_buffer:
            fps_str = f"{sum(self._fps_buffer) / len(self._fps_buffer):.1f}"
        codes = ", ".join(rec.anomaly_codes) if rec.anomaly_codes else "—"

        self._update_status_telemetry(
            connection=f"● {status}",
            fps=fps_str or "--",
            latency=f"{latency_ms:.0f}ms",
            frame=f"#{rec.frame_number}",
            anomaly=codes,
        )

    # ==================================================================
    # Button slots
    # ==================================================================

    def _on_open_camera(self) -> None:
        """Open a file-or-directory dialog and initialise the frame source."""
        if self._running:
            self._on_stop_detect()

        path = self._pick_source()
        if not path:
            return

        self._init_source(path)

    def _pick_source(self) -> str | None:
        """Single file dialog; no chained second popup."""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择视频或图片文件",
            "data",
            "媒体文件 (*.mp4 *.avi *.mkv *.png *.jpg *.jpeg *.bmp *.tif *.tiff);;所有文件 (*)",
        )
        return path or None

    def _on_open_directory(self) -> None:
        """Open an image directory (explicit menu action, not a chained fallback)."""
        if self._running:
            self._on_stop_detect()

        path = QFileDialog.getExistingDirectory(self, "选择图片目录", "data")
        if not path:
            return

        self._init_source(path)

    def _on_start_detect(self) -> None:
        """Launch the offline detection pipeline."""
        if self._running:
            return

        if self._frame_source is None:
            # Try auto-init from known source
            if self._source_path:
                self._init_source(self._source_path)
            else:
                QMessageBox.information(
                    self, "提示", "请先点击“打开相机”选择图片目录或视频文件。"
                )
                return

        self._running = True
        self._frame_count = 0
        self._latest_displayed_frame_number = 0
        self._last_processed_frame_number = 0
        self._fps_buffer.clear()
        with self._latest_frame_lock:
            self._latest_frame = None
        with self._latest_result_lock:
            self._latest_result = None
        self._source_finished = False
        self._detection_generation += 1
        self._last_frame_time = time.perf_counter()

        # Match timer interval to the source's native frame rate.
        source_fps = self._frame_source.native_fps if self._frame_source else 30.0
        self._source_fps = source_fps
        interval_ms = int(round(1000.0 / source_fps))
        self._frame_timer.setInterval(max(interval_ms, 1))

        self._init_pipeline()
        self._start_realtime_workers()
        self._frame_timer.start()
        self._result_timer.start()
        self._set_pool_status("WARNING")
        self._clear_video_canvas("检测启动中...")
        self._update_status_telemetry(connection="● 检测中", fps="--", latency="--", frame="#0", anomaly="—")

    def _on_stop_detect(self) -> None:
        """Stop the detection pipeline."""
        self._running = False
        self._frame_timer.stop()
        self._capture_stop_event.set()
        self._inference_stop_event.set()
        self._detection_generation += 1
        self._trend_panel.flush()  # flush current partial-second averages
        if self._pipeline is not None:
            # Pipeline holds no persistent state to release
            pass

        # Keep last overlay and status visible so user can review the final result.
        # The lamp must match the overlay text; do not hardcode to WARNING.
        if self._frame_source is not None:
            self._set_pool_status(self._last_status)
            if self._last_overlay is not None:
                self.show_frame(self._last_overlay)
            else:
                self._clear_video_canvas("检测已暂停")
            self._update_status_telemetry(connection="● 已暂停", fps="--", latency="--", anomaly="—")
        else:
            self._set_pool_status(self._last_status)
            if self._last_overlay is not None:
                self.show_frame(self._last_overlay)
            else:
                self._clear_video_canvas("Status: IDLE")
            self._update_status_telemetry(connection="● 就绪", fps="--", latency="--", frame="--", anomaly="—")

    def _on_close_camera(self) -> None:
        """Release the frame source and reset the display."""
        if self._running:
            self._on_stop_detect()

        if self._frame_source is not None:
            self._frame_source.close()
            self._frame_source = None

        self._pipeline = None
        self._frame_count = 0
        self._fps_buffer.clear()
        self._last_frame_time = None
        self._last_overlay = None
        self._last_status = "IDLE"
        self._latest_detection_mask = None
        self._latest_detection_geometry = None
        self._latest_detection_deviation = None
        self._latest_detection_instances = ()
        self._latest_detection_until = 0.0
        self._cached_mask_rgba = None
        self._trend_panel.clear()
        self._clear_multi_pool_tables()
        self._capture_stop_event.set()
        self._inference_stop_event.set()
        with self._latest_frame_lock:
            self._latest_frame = None
        with self._latest_result_lock:
            self._latest_result = None
        self._latest_displayed_frame_number = 0
        self._last_processed_frame_number = 0
        self._detection_generation += 1

        self.apply_display_state(
            UiDisplayState(status="IDLE", video_text="Status: CLOSED")
        )
        self._update_status_telemetry(connection="● 就绪", fps="--", latency="--", frame="--", anomaly="—")
        self.statusBar.showMessage("相机已关闭", 3000)

    # ==================================================================
    # Config / calibration / save (placeholder slots)
    # ==================================================================

    def _on_calibration(self) -> None:
        self._show_placeholder("相机标定")

    def _on_save_result(self) -> None:
        """Export detection results: video overlay + CSV/JSON data export."""
        if self._database is None:
            self._show_placeholder("保存结果")
            return
        if self._export_future is not None and not self._export_future.done():
            QMessageBox.information(self, "正在导出", "检测结果正在导出，请稍后。")
            return

        # Offer combined export: video + CSV + JSON
        base_path, _ = QFileDialog.getSaveFileName(
            self,
            "导出检测结果（将生成 .mp4 / .csv / .json）",
            "output/exports/result_detection",
            "基础文件名 (*)",
        )
        if not base_path:
            return
        base = Path(base_path)
        video_path = base.with_suffix(".mp4")
        records_csv_path = base.with_name(base.stem + "_records.csv")
        instances_csv_path = base.with_name(base.stem + "_pool_instances.csv")
        json_path = base.with_name(base.stem + ".json")

        source = self._source_path
        database = self._database

        def _export_all() -> Path:
            from src.data.export import (
                export_all_to_json,
                export_pool_instances_to_csv,
                export_records_to_csv,
            )
            from src.pipeline.offline import run_source

            # Always export database records.
            export_records_to_csv(database.path, records_csv_path)
            export_pool_instances_to_csv(database.path, instances_csv_path)
            export_all_to_json(database.path, json_path)

            # Export overlay video if we have a source.
            if source:
                summary = run_source(
                    source=source,
                    database=database,
                    save_overlays=False,
                    export_video=video_path,
                    persist_records=False,
                )
                return summary.video_path or video_path
            return video_path

        self.statusBar.showMessage(f"正在导出检测结果: {base}")
        self._export_future = self._export_executor.submit(_export_all)
        self._export_timer.start()

    def _poll_export_result(self) -> None:
        """Notify the user when background export finishes."""
        future = self._export_future
        if future is None or not future.done():
            return

        self._export_future = None
        self._export_timer.stop()
        try:
            path = future.result()
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", str(exc))
            self.statusBar.showMessage("检测结果导出失败", 8000)
            return

        self.statusBar.showMessage(f"检测结果已导出: {path}", 10000)
        QMessageBox.information(self, "导出完成", f"检测结果已导出到:\n{path.parent}")

    def _on_camera_config(self) -> None:
        self._show_placeholder("相机配置")

    def _on_calibration_config(self) -> None:
        self._show_placeholder("标定配置")

    def _on_recipe_config(self) -> None:
        self._show_placeholder("工艺配方")

    # ==================================================================
    # Internal helpers
    # ==================================================================

    def _init_source(self, path_str: str) -> None:
        """Create a ``FrameSource`` from *path_str* (dir / video / image)."""
        try:
            self._capture_stop_event.set()
            self._inference_stop_event.set()
            if self._frame_source is not None:
                self._frame_source.close()
            self._frame_source = FrameSource(path_str)
            self._last_overlay = None
            self._last_status = "IDLE"
            self._latest_detection_mask = None
            self._latest_detection_geometry = None
            self._latest_detection_deviation = None
            self._latest_detection_until = 0.0
            self._cached_mask_rgba = None
            self._source_finished = False
            self._latest_displayed_frame_number = 0
            self._last_processed_frame_number = 0
            self._latest_detection_instances = ()
            with self._latest_frame_lock:
                self._latest_frame = None
            with self._latest_result_lock:
                self._latest_result = None
            self._source_path = path_str
            # Reset visual state: trend curves, data tables, status lamp.
            self._trend_panel.clear()
            self._clear_multi_pool_tables()
            self._set_pool_status("IDLE")
            # Immediately show a preview without consuming the first frame.
            preview = self._frame_source.preview_frame()
            if preview is not None:
                self.show_frame(preview.image)
            else:
                self._clear_video_canvas("无法读取源文件")
            self._update_status_telemetry(connection="● 已连接", frame="--", fps="--", latency="--")
            self.statusBar.showMessage(f"已加载源: {path_str}", 5000)
        except Exception as exc:
            self._clear_video_canvas("加载源失败")
            self.statusBar.showMessage(f"加载源失败: {exc}")

    def _init_pipeline(self) -> None:
        """Lazy-init the offline detection pipeline (reused across frames)."""
        if self._pipeline is not None:
            return
        if self._database is None:
            self._database = Database("output/database/meltpool.db")
            self._database.initialize()
        config = load_pipeline_config()
        self._pipeline = OfflineDetectionPipeline(
            config=config,
            database=self._database,
            create_overlay=True,
            save_overlays=False,
        )

    def _advance_mock_state(self) -> None:
        """Cycle to the next mock state (for ``--mock`` mode)."""
        self._mock_index = (self._mock_index + 1) % len(self._mock_states)
        self.apply_display_state(self._mock_states[self._mock_index])

    def _show_placeholder(self, title: str) -> None:
        """Display a placeholder dialog for unimplemented features."""
        QMessageBox.information(
            self, title,
            f"“{title}”是 UI 占位入口，尚未接入业务逻辑。",
        )
        self.statusBar.showMessage(f"{title}: UI 占位，待接入业务逻辑", 5000)

    # ==================================================================
    # Lifecycle
    # ==================================================================

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        """Clean shutdown: stop timers and release sources."""
        self._mock_timer.stop()
        self._result_timer.stop()
        self._export_timer.stop()
        self._capture_stop_event.set()
        self._inference_stop_event.set()
        if self._running:
            self._on_stop_detect()
        if self._frame_source is not None:
            self._frame_source.close()
            self._frame_source = None
        self._capture_executor.shutdown(wait=False, cancel_futures=True)
        self._inference_executor.shutdown(wait=False, cancel_futures=True)
        self._export_executor.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)
