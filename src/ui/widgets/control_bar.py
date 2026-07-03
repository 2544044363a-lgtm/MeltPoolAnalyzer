"""Bottom control bar — START / STOP / RESET buttons + status indicator."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from src.ui.theme import (
    COLOR_BG,
    COLOR_BORDER,
    COLOR_START_GREEN,
    COLOR_STOP_RED,
    COLOR_RESET_GRAY,
    COLOR_STATUS_RUNNING,
    COLOR_STATUS_IDLE,
    COLOR_TEXT_SECONDARY,
    FONT_MONOSPACE,
    FONT_SIZE_SM,
    FONT_SIZE_BODY,
    BUTTON_WIDTH,
    BUTTON_HEIGHT,
    CONTROL_BAR_HEIGHT,
    WINDOW_WIDTH,
)


class ControlBar(QWidget):
    """Bottom control bar with action buttons and status indicator.

    Signals:
        start_clicked: emitted when START is pressed.
        stop_clicked: emitted when STOP is pressed.
        reset_clicked: emitted when RESET is pressed.
    """

    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(CONTROL_BAR_HEIGHT)
        self.setMinimumWidth(WINDOW_WIDTH)
        self.setStyleSheet(f"""
            ControlBar {{
                background-color: {COLOR_BG};
                border-top: 1px solid {COLOR_BORDER};
            }}
        """)
        self._blink_on = True
        self._build()

        # Blink timer
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(500)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self._blink_timer.start()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 20, 0)

        # --- Centered buttons ---
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(16)

        self._btn_start = QPushButton("START")
        self._btn_start.setFixedSize(BUTTON_WIDTH, BUTTON_HEIGHT)
        self._btn_start.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_START_GREEN};
                color: #FFFFFF;
                border: none;
                border-radius: 4px;
                font-size: {FONT_SIZE_BODY}px;
                font-weight: bold;
                font-family: {FONT_MONOSPACE};
            }}
            QPushButton:hover {{
                background-color: #00E676;
            }}
            QPushButton:pressed {{
                background-color: #00A844;
            }}
            QPushButton:disabled {{
                background-color: #2E4A3A;
                color: #6A8A7A;
            }}
        """)
        self._btn_start.clicked.connect(self._on_start)

        self._btn_stop = QPushButton("STOP")
        self._btn_stop.setFixedSize(BUTTON_WIDTH, BUTTON_HEIGHT)
        self._btn_stop.setEnabled(False)
        self._btn_stop.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_STOP_RED};
                color: #FFFFFF;
                border: none;
                border-radius: 4px;
                font-size: {FONT_SIZE_BODY}px;
                font-weight: bold;
                font-family: {FONT_MONOSPACE};
            }}
            QPushButton:hover {{
                background-color: #FF3D40;
            }}
            QPushButton:pressed {{
                background-color: #D5001C;
            }}
            QPushButton:disabled {{
                background-color: #4A2E30;
                color: #8A6A6C;
            }}
        """)
        self._btn_stop.clicked.connect(self._on_stop)

        self._btn_reset = QPushButton("RESET")
        self._btn_reset.setFixedSize(BUTTON_WIDTH, BUTTON_HEIGHT)
        self._btn_reset.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_RESET_GRAY};
                color: #FFFFFF;
                border: none;
                border-radius: 4px;
                font-size: {FONT_SIZE_BODY}px;
                font-weight: bold;
                font-family: {FONT_MONOSPACE};
            }}
            QPushButton:hover {{
                background-color: #78909C;
            }}
            QPushButton:pressed {{
                background-color: #4A6470;
            }}
            QPushButton:disabled {{
                background-color: #3A4045;
                color: #6A7075;
            }}
        """)
        self._btn_reset.clicked.connect(self._on_reset)

        btn_layout.addWidget(self._btn_start)
        btn_layout.addWidget(self._btn_stop)
        btn_layout.addWidget(self._btn_reset)

        # --- Right status indicator ---
        right = QHBoxLayout()
        right.setSpacing(8)
        right.addStretch()

        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet(f"""
            color: {COLOR_STATUS_IDLE};
            font-size: {FONT_SIZE_SM}px;
        """)
        self._status_dot.setFixedWidth(18)

        self._status_text = QLabel("IDLE")
        self._status_text.setStyleSheet(f"""
            font-family: {FONT_MONOSPACE};
            font-size: {FONT_SIZE_BODY}px;
            color: {COLOR_TEXT_SECONDARY};
            font-weight: bold;
        """)

        right.addWidget(self._status_dot)
        right.addWidget(self._status_text)

        layout.addStretch(2)
        layout.addLayout(btn_layout)
        layout.addStretch(1)
        layout.addLayout(right)

    # -- internal -----------------------------------------------------------

    def _on_start(self) -> None:
        self.set_running(True)
        self.start_clicked.emit()

    def _on_stop(self) -> None:
        self.set_running(False)
        self.stop_clicked.emit()

    def _on_reset(self) -> None:
        self._btn_start.setEnabled(True)
        self._btn_stop.setEnabled(False)
        self._status_text.setText("IDLE")
        self._update_dot_color(COLOR_STATUS_IDLE)
        self.reset_clicked.emit()

    def _toggle_blink(self) -> None:
        self._blink_on = not self._blink_on
        if self._status_text.text() == "RUNNING":
            color = COLOR_STATUS_RUNNING if self._blink_on else "transparent"
            self._status_dot.setStyleSheet(f"color: {color}; font-size: {FONT_SIZE_SM}px;")

    def _update_dot_color(self, color: str) -> None:
        self._status_dot.setStyleSheet(f"color: {color}; font-size: {FONT_SIZE_SM}px;")

    # -- public -------------------------------------------------------------

    def set_running(self, running: bool) -> None:
        """Toggle button enable states between START and STOP."""
        self._btn_start.setEnabled(not running)
        self._btn_stop.setEnabled(running)
        if running:
            self._status_text.setText("RUNNING")
            self._blink_on = True
            self._update_dot_color(COLOR_STATUS_RUNNING)
        else:
            self._status_text.setText("STOPPED")
            self._blink_on = True
            self._update_dot_color(COLOR_STATUS_IDLE)

    def set_status(self, status: str) -> None:
        """Set status text without changing button states."""
        self._status_text.setText(status)
        color_map = {
            "RUNNING": COLOR_STATUS_RUNNING,
            "IDLE": COLOR_STATUS_IDLE,
            "STOPPED": COLOR_STATUS_IDLE,
            "WARNING": "#FFD600",
            "ERROR": "#FF1744",
        }
        self._update_dot_color(color_map.get(status, COLOR_STATUS_IDLE))
