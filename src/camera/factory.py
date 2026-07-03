"""Camera factory for configured runtime adapters."""

from __future__ import annotations

from src.camera.base_camera import BaseCamera
from src.camera.basler_camera import BaslerCamera
from src.camera.config import CameraConfig, load_camera_config
from src.camera.hikvision_camera import HikvisionCamera
from src.camera.opencv_camera import OpenCVCamera
from src.camera.runtime import ManagedCamera
from src.camera.video_source import VideoSource


def create_camera_from_config(config: CameraConfig) -> ManagedCamera:
    """Create a managed camera with reconnect and health tracking."""

    return ManagedCamera(lambda: create_raw_camera_from_config(config), config)


def create_camera_from_config_file(path: str = "config/camera_config.json") -> ManagedCamera:
    return create_camera_from_config(load_camera_config(path))


def create_raw_camera_from_config(config: CameraConfig) -> BaseCamera:
    """Create the low-level camera adapter selected by driver."""

    if config.driver == "opencv":
        return OpenCVCamera(config.source)
    if config.driver in {"video_file", "network_stream"}:
        return VideoSource(config.source)
    if config.driver == "hikvision_mvs":
        return HikvisionCamera(config)
    if config.driver == "basler_pylon":
        return BaslerCamera(config)
    raise ValueError(f"unsupported camera driver: {config.driver}")
