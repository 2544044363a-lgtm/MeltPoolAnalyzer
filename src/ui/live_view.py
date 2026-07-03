"""Live/offline detection view for PyQt6."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.data.database import Database
from src.pipeline.offline import OfflineDetectionPipeline, load_pipeline_config

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


@dataclass
class UiFrame:
    image: np.ndarray
    frame_number: int


class FrameSource:
    """Image folder/image/video frame provider for UI validation."""

    image_suffixes = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}

    # Default playback speed for non-video sources (images, directories).
    _DEFAULT_IMAGE_FPS: float = 5.0

    def __init__(self, source: str | None) -> None:
        self.source = source
        self._image_files: list[Path] = []
        self._index = 0
        self._cap = None
        self._single_image: np.ndarray | None = None
        self._single_consumed = False
        self._native_fps: float | None = None
        self._open()

    @property
    def native_fps(self) -> float:
        """Frame rate of the underlying source.

        Returns the video's native FPS (from cv2.CAP_PROP_FPS), or a default
        for image folders / single images so the timer matches the content.
        """
        if self._native_fps is not None:
            return self._native_fps
        return self._DEFAULT_IMAGE_FPS

    def _open(self) -> None:
        if cv2 is None:
            raise RuntimeError("opencv-python is required for UI source playback")
        if not self.source:
            default_dir = Path("data/test_images")
            self.source = str(default_dir) if default_dir.exists() else None
        if not self.source:
            return

        path = Path(self.source)
        if path.exists() and path.is_dir():
            self._image_files = sorted(
                item for item in path.iterdir() if item.is_file() and item.suffix.lower() in self.image_suffixes
            )
            self._native_fps = self._DEFAULT_IMAGE_FPS
            return

        if path.exists() and path.suffix.lower() in self.image_suffixes:
            self._single_image = cv2.imread(str(path))
            self._native_fps = self._DEFAULT_IMAGE_FPS
            return

        self._cap = cv2.VideoCapture(int(self.source) if str(self.source).isdigit() else self.source)
        if not self._cap.isOpened():
            raise RuntimeError(f"cannot open source: {self.source}")
        # Read the video's real frame rate so the timer can match it.
        cap_fps = self._cap.get(cv2.CAP_PROP_FPS)
        self._native_fps = float(cap_fps) if cap_fps and cap_fps > 0 else 30.0

    def next_frame(self) -> UiFrame | None:
        if self._single_image is not None:
            if self._single_consumed:
                return None
            self._single_consumed = True
            return UiFrame(self._single_image, 1)

        if self._image_files:
            if self._index >= len(self._image_files):
                return None
            path = self._image_files[self._index]
            self._index += 1
            image = cv2.imread(str(path)) if cv2 is not None else None
            if image is None:
                return self.next_frame()
            return UiFrame(image, self._index)

        if self._cap is not None:
            ok, frame = self._cap.read()
            if not ok:
                return None
            self._index += 1
            return UiFrame(frame, self._index)

        return None

    def preview_frame(self) -> UiFrame | None:
        """Return a preview frame without advancing playback state."""
        if self._single_image is not None:
            return UiFrame(self._single_image, 1)

        if self._image_files:
            if not self._image_files:
                return None
            image = cv2.imread(str(self._image_files[0])) if cv2 is not None else None
            if image is None:
                return None
            return UiFrame(image, 1)

        if self._cap is not None:
            pos = self._cap.get(cv2.CAP_PROP_POS_FRAMES) if cv2 is not None else 0
            ok, frame = self._cap.read()
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
            if not ok:
                return None
            frame_number = int(pos) + 1
            return UiFrame(frame, frame_number)

        return None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
        self._cap = None


class LiveDetectionWidget(QWidget):
    """Main detection page used for offline/video validation."""

    def __init__(self, source: str | None, database_path: str = "output/database/meltpool.db") -> None:
        super().__init__()
        self.source_path = source
        self.database = Database(database_path)
        self.database.initialize()
        self.pipeline = OfflineDetectionPipeline(
            config=load_pipeline_config(),
            database=self.database,
            create_overlay=True,
            save_overlays=False,
        )
        self.frame_source: FrameSource | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.process_next_frame)

        self.video_label = QLabel("未加载图像源")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setMinimumSize(720, 420)
        self.video_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.video_label.setStyleSheet("background:#111; color:#ddd; border:1px solid #444;")

        self.status_label = QLabel("IDLE")
        self.frame_label = QLabel("0")
        self.width_label = QLabel("-")
        self.height_label = QLabel("-")
        self.area_label = QLabel("-")
        self.deviation_label = QLabel("-")
        self.confidence_label = QLabel("-")
        self.message_label = QLabel("-")
        self.message_label.setWordWrap(True)

        self.start_button = QPushButton("开始检测")
        self.stop_button = QPushButton("停止")
        self.step_button = QPushButton("单帧")
        self.open_file_button = QPushButton("打开图片/视频")
        self.open_dir_button = QPushButton("打开目录")

        self.start_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(self.stop)
        self.step_button.clicked.connect(self.process_next_frame)
        self.open_file_button.clicked.connect(self.open_file)
        self.open_dir_button.clicked.connect(self.open_directory)

        self._build_layout()
        self.load_source(source)

    def _build_layout(self) -> None:
        controls = QHBoxLayout()
        controls.addWidget(self.open_file_button)
        controls.addWidget(self.open_dir_button)
        controls.addWidget(self.start_button)
        controls.addWidget(self.step_button)
        controls.addWidget(self.stop_button)
        controls.addStretch(1)

        metrics = QGroupBox("实时检测结果")
        grid = QGridLayout(metrics)
        rows = [
            ("状态", self.status_label),
            ("帧号", self.frame_label),
            ("宽度(px)", self.width_label),
            ("高度(px)", self.height_label),
            ("面积(px²)", self.area_label),
            ("偏差(px)", self.deviation_label),
            ("置信度", self.confidence_label),
            ("信息", self.message_label),
        ]
        for row, (name, label) in enumerate(rows):
            grid.addWidget(QLabel(name), row, 0)
            grid.addWidget(label, row, 1)

        right = QVBoxLayout()
        right.addWidget(metrics)
        right.addStretch(1)

        body = QHBoxLayout()
        body.addWidget(self.video_label, stretch=4)
        body.addLayout(right, stretch=1)

        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(body)

    def load_source(self, source: str | None) -> None:
        self.stop()
        if self.frame_source is not None:
            self.frame_source.close()
        self.source_path = source
        try:
            self.frame_source = FrameSource(source)
            self.message_label.setText(f"源: {self.frame_source.source or '未设置'}")
            # Immediately show a preview without consuming the first frame.
            preview = self.frame_source.preview_frame()
            if preview is not None:
                self._show_image(preview.image)
            else:
                self.video_label.setText("无法读取源文件")
        except Exception as exc:
            self.frame_source = None
            self.message_label.setText(f"加载源失败: {exc}")

    def start(self) -> None:
        if self.frame_source is None:
            self.load_source(self.source_path)
        # Match playback speed to the source (video FPS or image default).
        source_fps = self.frame_source.native_fps if self.frame_source else 30.0
        interval_ms = int(round(1000.0 / source_fps))
        self.timer.setInterval(max(interval_ms, 1))
        self.timer.start()

    def stop(self) -> None:
        self.timer.stop()

    def open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "打开图片或视频",
            "data",
            "Media Files (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.mp4 *.avi *.mov);;All Files (*)",
        )
        if path:
            self.load_source(path)

    def open_directory(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "打开图片目录", "data/test_images")
        if path:
            self.load_source(path)

    def process_next_frame(self) -> None:
        if self.frame_source is None:
            return
        frame = self.frame_source.next_frame()
        if frame is None:
            self.stop()
            self.message_label.setText("检测完成")
            return

        try:
            result = self.pipeline.process_frame(frame.image, frame.frame_number)
        except Exception as exc:
            self.stop()
            self.status_label.setText("ERROR")
            self.message_label.setText(str(exc))
            return

        self.status_label.setText(result.record.status.value)
        self.frame_label.setText(str(result.record.frame_number))
        self.width_label.setText(f"{result.geometry.width_px:.2f}")
        self.height_label.setText(f"{result.geometry.height_px:.2f}")
        self.area_label.setText(f"{result.geometry.area_px:.2f}")
        if result.record.deviation is not None:
            self.deviation_label.setText(f"{result.record.deviation.signed_deviation_px:.2f}")
        self.confidence_label.setText(f"{result.record.confidence:.3f}")
        self.message_label.setText(result.judgment.message)
        if result.overlay is not None:
            self._show_image(result.overlay)

    def _show_image(self, image: np.ndarray) -> None:
        if image.ndim == 2:
            qimage = QImage(image.data, image.shape[1], image.shape[0], image.strides[0], QImage.Format.Format_Grayscale8)
        else:
            rgb = image[:, :, ::-1].copy()
            qimage = QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(qimage)
        scaled = pixmap.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled)

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.stop()
        if self.frame_source is not None:
            self.frame_source.close()
        super().closeEvent(event)
