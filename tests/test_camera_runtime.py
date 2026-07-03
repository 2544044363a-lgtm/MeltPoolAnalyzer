from __future__ import annotations

import time

import numpy as np
import pytest

from src.camera.base_camera import BaseCamera, CameraFrame
from src.camera.config import CameraConfig
from src.camera.factory import create_raw_camera_from_config
from src.camera.health import CameraConnectionState
from src.camera.opencv_camera import OpenCVCamera
from src.camera.runtime import ManagedCamera
from src.runtime.controller import RealtimePipelineController


def _config(**overrides) -> CameraConfig:
    data = {
        "camera_id": "cam-runtime-test",
        "driver": "opencv",
        "source": 0,
        "exposure_us": 5000.0,
        "gain": 0.0,
        "fps": 30.0,
        "width": 64,
        "height": 48,
        "trigger_mode": "off",
        "reconnect_attempts": 1,
        "reconnect_interval_ms": 1,
        "frame_timeout_ms": 1000,
    }
    data.update(overrides)
    return CameraConfig(**data)


class FlakyCamera(BaseCamera):
    def __init__(self) -> None:
        self.open_count = 0
        self.closed = False
        self.failed_once = False

    def open(self) -> None:
        self.open_count += 1

    def close(self) -> None:
        self.closed = True

    def grab_frame(self) -> CameraFrame:
        if not self.failed_once:
            self.failed_once = True
            raise RuntimeError("temporary frame timeout")
        image = np.full((8, 8, 3), 255, dtype=np.uint8)
        return CameraFrame(image=image, frame_number=1, timestamp_ns=time.perf_counter_ns())


class AlwaysFailCamera(BaseCamera):
    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def grab_frame(self) -> CameraFrame:
        raise RuntimeError("camera disconnected")


def test_camera_factory_selects_opencv_adapter():
    raw_camera = create_raw_camera_from_config(_config())

    assert isinstance(raw_camera, OpenCVCamera)


def test_managed_camera_recovers_after_transient_grab_failure():
    camera = FlakyCamera()
    managed = ManagedCamera(lambda: camera, _config())

    managed.open()
    frame = managed.grab_frame()
    health = managed.health()

    assert frame.frame_number == 1
    assert camera.open_count == 2
    assert health.received_frames == 1
    assert health.dropped_frames == 1
    assert health.consecutive_failures == 0
    assert health.state == CameraConnectionState.DEGRADED


def test_managed_camera_reports_fault_after_reconnect_exhausted():
    managed = ManagedCamera(lambda: AlwaysFailCamera(), _config(reconnect_attempts=1))
    managed.open()

    with pytest.raises(RuntimeError, match="camera disconnected"):
        managed.grab_frame()

    health = managed.health()
    assert health.state == CameraConnectionState.FAULT
    assert health.consecutive_failures == 2
    assert health.last_error is not None


def test_realtime_controller_snapshot_includes_managed_camera_health():
    camera = FlakyCamera()
    managed = ManagedCamera(lambda: camera, _config(reconnect_attempts=1))
    controller = RealtimePipelineController(
        camera=managed,
        inference_handler=lambda frame: frame,
        measurement_handler=lambda frame: frame.frame_number,
        capture_limit=1,
    )

    controller.start()
    controller.join(timeout=2)
    snapshot = controller.snapshot()

    assert snapshot.camera_health is not None
    assert snapshot.camera_health.received_frames == 1
    assert snapshot.camera_health.dropped_frames == 1
