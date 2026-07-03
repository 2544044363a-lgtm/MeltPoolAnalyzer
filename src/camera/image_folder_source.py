"""Image file and folder source exposed through the camera adapter contract."""

from __future__ import annotations

import time
from pathlib import Path

from src.camera.base_camera import BaseCamera, CameraFrame

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


class ImageFolderSource(BaseCamera):
    """Read one image file or a sorted folder as a finite camera stream."""

    def __init__(self, source: str | Path) -> None:
        self.source = Path(source)
        self._files: list[Path] = []
        self._index = 0

    def open(self) -> None:
        if cv2 is None:
            raise RuntimeError("opencv-python is required for ImageFolderSource")
        if not self.source.exists():
            raise FileNotFoundError(self.source)

        if self.source.is_dir():
            self._files = sorted(
                path
                for path in self.source.iterdir()
                if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
            )
        elif self.source.suffix.lower() in IMAGE_SUFFIXES:
            self._files = [self.source]
        else:
            raise ValueError(f"unsupported image source: {self.source}")

        if not self._files:
            raise FileNotFoundError(f"no supported images found in {self.source}")
        self._index = 0

    def close(self) -> None:
        self._files = []
        self._index = 0

    def grab_frame(self) -> CameraFrame:
        if not self._files:
            raise RuntimeError("image source is not open")
        if self._index >= len(self._files):
            raise EOFError("image source ended")

        path = self._files[self._index]
        image = cv2.imread(str(path))
        if image is None:
            raise RuntimeError(f"cannot read image: {path}")

        self._index += 1
        return CameraFrame(image=image, frame_number=self._index, timestamp_ns=time.perf_counter_ns())
