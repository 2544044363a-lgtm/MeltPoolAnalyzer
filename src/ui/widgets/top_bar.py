"""Top status bar — system info, recipe/model names, performance metrics."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

from src.ui.theme import (
    COLOR_ACCENT_GREEN,
    COLOR_SURFACE,
    COLOR_BORDER,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_STATUS_RUNNING,
    COLOR_STATUS_IDLE,
    FONT_MONOSPACE,
    FONT_SIZE_SM,
    FONT_SIZE_BODY,
    TOP_BAR_HEIGHT,
    WINDOW_WIDTH,
)


class TopBar(QWidget):
    """Top status bar showing system identity, status, and live performance.

    Height: 60px, full width, dark surface background with bottom border.
    """

    def __init__(self, version: str = "v1.0", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._version = version
        self.setFixedHeight(TOP_BAR_HEIGHT)
        self.setMinimumWidth(WINDOW_WIDTH)
        self.setStyleSheet(f"""
            TopBar {{
                background-color: {COLOR_SURFACE};
                border-bottom: 1px solid {COLOR_BORDER};
            }}
        """)
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(0)

        # --- Left: system name + status ---
        left = QHBoxLayout()
        left.setSpacing(12)

        self._lbl_system = QLabel(f"System: Welding Monitoring {self._version}")
        self._lbl_system.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_PRIMARY};
        """)

        # Status dot
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet(f"""
            color: {COLOR_STATUS_IDLE};
            font-size: {FONT_SIZE_SM}px;
        """)
        self._status_dot.setFixedWidth(16)

        self._lbl_status = QLabel("IDLE")
        self._lbl_status.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_SECONDARY};
            font-weight: bold;
        """)

        left.addWidget(self._lbl_system)
        left.addWidget(self._status_dot)
        left.addWidget(self._lbl_status)
        left.addStretch()

        # --- Center: recipe + model ---
        center = QHBoxLayout()
        center.setSpacing(24)

        self._lbl_recipe = QLabel("Recipe: --")
        self._lbl_recipe.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_SECONDARY};
        """)

        self._lbl_model = QLabel("Model: YOLO11m-seg")
        self._lbl_model.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_SECONDARY};
        """)

        center.addStretch()
        center.addWidget(self._lbl_recipe)
        center.addWidget(self._lbl_model)
        center.addStretch()

        # --- Right: FPS / Latency / GPU ---
        right = QHBoxLayout()
        right.setSpacing(20)

        self._lbl_fps = self._make_perf_label("FPS: --")
        self._lbl_latency = self._make_perf_label("Latency: --ms")
        self._lbl_gpu = self._make_perf_label("GPU: --%")

        right.addStretch()
        right.addWidget(self._lbl_fps)
        right.addWidget(self._lbl_latency)
        right.addWidget(self._lbl_gpu)

        layout.addLayout(left, 2)
        layout.addLayout(center, 3)
        layout.addLayout(right, 2)

    @staticmethod
    def _make_perf_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_SM}px;
            color: {COLOR_TEXT_SECONDARY};
        """)
        return lbl

    # -- public slots -------------------------------------------------------

    def update_fps(self, fps: float) -> None:
        self._lbl_fps.setText(f"FPS: {fps:.0f}")

    def update_latency(self, latency_ms: float) -> None:
        self._lbl_latency.setText(f"Latency: {latency_ms:.0f}ms")

    def update_gpu(self, gpu_pct: float) -> None:
        self._lbl_gpu.setText(f"GPU: {gpu_pct:.0f}%")

    def update_status(self, status: str) -> None:
        """Update status text and dot color.

        Args:
            status: One of RUNNING, IDLE, WARNING, ERROR.
        """
        self._lbl_status.setText(status)
        color_map = {
            "RUNNING": COLOR_STATUS_RUNNING,
            "IDLE": COLOR_STATUS_IDLE,
            "WARNING": "#FFD600",
            "ERROR": "#FF1744",
            "GOOD": COLOR_STATUS_RUNNING,
            "NG": "#FF1744",
        }
        color = color_map.get(status, COLOR_STATUS_IDLE)
        self._status_dot.setStyleSheet(f"color: {color}; font-size: {FONT_SIZE_SM}px;")

    def update_recipe(self, name: str) -> None:
        self._lbl_recipe.setText(f"Recipe: {name}")

    def update_model(self, name: str) -> None:
        self._lbl_model.setText(f"Model: {name}")
