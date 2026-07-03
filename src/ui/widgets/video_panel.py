"""Video display panel — shows camera frames with mask overlay and info text."""

from __future__ import annotations

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from src.ui.theme import (
    COLOR_BG,
    COLOR_BORDER_VIDEO,
    COLOR_ACCENT_GREEN,
    COLOR_TEXT_PRIMARY,
    COLOR_MASK_RED,
    FONT_MONOSPACE,
    FONT_SIZE_SM,
    VIDEO_WIDTH,
    VIDEO_HEIGHT,
    VIDEO_PADDING,
)

try:
    import cv2  # noqa: F401
except ImportError:
    cv2 = None


class VideoPanel(QWidget):
    """Video display area with auto-scaled pixmap rendering.

    Displays a numpy image (BGR or RGB) scaled to fill the panel.
    Overlays info text (FPS, latency, frame ID) via QPainter.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(VIDEO_WIDTH, VIDEO_HEIGHT)
        self.setStyleSheet(f"""
            VideoPanel {{
                background-color: #0E141B;
                border: 1px solid {COLOR_BORDER_VIDEO};
            }}
        """)
        self._overlay_text: dict[str, str] = {}
        self._fps = "--"
        self._latency = "--"
        self._frame_id = "--"
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(VIDEO_PADDING, VIDEO_PADDING, VIDEO_PADDING, VIDEO_PADDING)

        self._video_label = QLabel("NO SIGNAL")
        self._video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._video_label.setMinimumSize(1260, 820)
        self._video_label.setStyleSheet(f"""
            QLabel {{
                background-color: #0A0F14;
                color: {COLOR_TEXT_PRIMARY};
                font-family: {FONT_MONOSPACE};
                font-size: {FONT_SIZE_SM}px;
                border: none;
            }}
        """)

        layout.addWidget(self._video_label)

    # ------------------------------------------------------------------
    def show_frame(self, image: np.ndarray) -> None:
        """Display a numpy image (BGR or RGB) in the video area.

        The image is scaled to fill the label with KeepAspectRatio.
        Overlay text is painted on top afterward.
        """
        if image is None or image.size == 0:
            self._video_label.setText("NO SIGNAL")
            return

        h, w = image.shape[:2]
        bytes_per_line = 0

        if image.ndim == 2:
            # Grayscale
            qimage = QImage(image.data, w, h, image.strides[0], QImage.Format.Format_Grayscale8)
        elif image.shape[2] == 3:
            # Assume BGR (OpenCV) → convert to RGB
            rgb = image[:, :, ::-1].copy()
            bytes_per_line = rgb.strides[0]
            qimage = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        elif image.shape[2] == 4:
            # BGRA → RGBA
            rgba = image[:, :, [2, 1, 0, 3]].copy()
            bytes_per_line = rgba.strides[0]
            qimage = QImage(rgba.data, w, h, bytes_per_line, QImage.Format.Format_RGBA8888)
        else:
            return

        pixmap = QPixmap.fromImage(qimage)
        label_size = self._video_label.size()

        # Scale to fit
        scaled = pixmap.scaled(
            label_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        # Paint overlay text onto the scaled pixmap
        final_pixmap = self._paint_overlay(scaled)

        self._video_label.setPixmap(final_pixmap)

    def _paint_overlay(self, pixmap: QPixmap) -> QPixmap:
        """Paint info text overlay in the top-left corner."""
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        font = QFont(FONT_MONOSPACE, FONT_SIZE_SM)
        font.setBold(True)
        painter.setFont(font)

        x, y = 15, 25
        line_height = 22

        # FPS — green
        painter.setPen(QPen(COLOR_ACCENT_GREEN))
        painter.drawText(x, y, f"FPS: {self._fps}")

        # Latency
        painter.setPen(QPen(COLOR_TEXT_PRIMARY))
        painter.drawText(x, y + line_height, f"Latency: {self._latency}")

        # Frame ID
        painter.drawText(x, y + line_height * 2, f"Frame: {self._frame_id}")

        painter.end()
        return pixmap

    # -- public slots -------------------------------------------------------

    def update_overlay_info(self, fps: str = "", latency: str = "", frame_id: str = "") -> None:
        """Set overlay info text. Re-paints on next show_frame call."""
        if fps:
            self._fps = fps
        if latency:
            self._latency = latency
        if frame_id:
            self._frame_id = frame_id

    def clear(self) -> None:
        """Reset to no-signal state."""
        self._video_label.clear()
        self._video_label.setText("NO SIGNAL")
