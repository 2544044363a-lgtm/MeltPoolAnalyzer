"""Hikvision MVS SDK adapter placeholder."""

from __future__ import annotations

from src.camera.base_camera import BaseCamera, CameraFrame
from src.camera.config import CameraConfig


class HikvisionCamera(BaseCamera):
    def __init__(self, config: CameraConfig) -> None:
        self.config = config

    def open(self) -> None:
        raise NotImplementedError(
            "Hikvision MVS SDK adapter requires vendor SDK binding for "
            f"camera source {self.config.source}"
        )

    def close(self) -> None:
        return None

    def grab_frame(self) -> CameraFrame:
        raise NotImplementedError("Hikvision MVS SDK adapter is not configured")
