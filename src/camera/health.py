"""Camera health state helpers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CameraConnectionState(str, Enum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTED = "CONNECTED"
    DEGRADED = "DEGRADED"
    FAULT = "FAULT"


@dataclass(frozen=True)
class CameraHealth:
    camera_id: str
    state: CameraConnectionState
    expected_fps: float
    measured_fps: float | None
    received_frames: int
    dropped_frames: int
    empty_frames: int
    consecutive_failures: int
    last_error: str | None = None

    @property
    def drop_rate(self) -> float:
        total = self.received_frames + self.dropped_frames
        return self.dropped_frames / total if total > 0 else 0.0

    @property
    def fps_ratio(self) -> float | None:
        if self.measured_fps is None or self.expected_fps <= 0:
            return None
        return self.measured_fps / self.expected_fps


@dataclass(frozen=True)
class CameraHealthThresholds:
    min_fps_ratio: float = 0.80
    warning_drop_rate: float = 0.05
    fault_consecutive_failures: int = 3


def evaluate_camera_health(
    camera_id: str,
    expected_fps: float,
    measured_fps: float | None,
    received_frames: int,
    dropped_frames: int = 0,
    empty_frames: int = 0,
    consecutive_failures: int = 0,
    last_error: str | None = None,
    thresholds: CameraHealthThresholds | None = None,
) -> CameraHealth:
    thresholds = thresholds or CameraHealthThresholds()
    state = CameraConnectionState.CONNECTED

    if consecutive_failures >= thresholds.fault_consecutive_failures:
        state = CameraConnectionState.FAULT
    elif received_frames <= 0 and consecutive_failures > 0:
        state = CameraConnectionState.FAULT
    else:
        total = received_frames + dropped_frames
        drop_rate = dropped_frames / total if total > 0 else 0.0
        fps_ratio = measured_fps / expected_fps if measured_fps is not None and expected_fps > 0 else None
        if empty_frames > 0 or drop_rate >= thresholds.warning_drop_rate:
            state = CameraConnectionState.DEGRADED
        if fps_ratio is not None and fps_ratio < thresholds.min_fps_ratio:
            state = CameraConnectionState.DEGRADED

    return CameraHealth(
        camera_id=camera_id,
        state=state,
        expected_fps=expected_fps,
        measured_fps=measured_fps,
        received_frames=received_frames,
        dropped_frames=dropped_frames,
        empty_frames=empty_frames,
        consecutive_failures=consecutive_failures,
        last_error=last_error,
    )
