"""Offline video source for tests and debugging."""

from __future__ import annotations

import time
from pathlib import Path

from src.camera.base_camera import BaseCamera, CameraFrame

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]


class VideoSource(BaseCamera):
    def __init__(self, source: str | int) -> None:
        self.source = source
        self._cap = None
        self._frame_number = 0

    def open(self) -> None:
        if cv2 is None:
            raise RuntimeError("opencv-python is required for VideoSource")
        if isinstance(self.source, str) and not self.source.isdigit() and not Path(self.source).exists():
            raise FileNotFoundError(self.source)
        self._cap = cv2.VideoCapture(int(self.source) if str(self.source).isdigit() else self.source)
        if not self._cap.isOpened():
            raise RuntimeError(f"cannot open video source: {self.source}")

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
        self._cap = None

    def grab_frame(self) -> CameraFrame:
        if self._cap is None:
            raise RuntimeError("video source is not open")
        ok, frame = self._cap.read()
        if not ok:
            raise EOFError("video source ended or frame read failed")
        self._frame_number += 1
        return CameraFrame(frame, self._frame_number, time.perf_counter_ns())

