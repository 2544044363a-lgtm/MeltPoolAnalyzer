"""Runtime camera wrapper with reconnect and health tracking."""

from __future__ import annotations

from collections.abc import Callable
import time

from src.camera.base_camera import BaseCamera, CameraFrame
from src.camera.config import CameraConfig
from src.camera.health import CameraHealth, evaluate_camera_health


class ManagedCamera(BaseCamera):
    """Wrap a camera adapter with reconnect and health statistics."""

    def __init__(
        self,
        camera_factory: Callable[[], BaseCamera],
        config: CameraConfig,
    ) -> None:
        self.camera_factory = camera_factory
        self.config = config
        self._camera: BaseCamera | None = None
        self._opened = False
        self._start_time: float | None = None
        self._received_frames = 0
        self._dropped_frames = 0
        self._empty_frames = 0
        self._consecutive_failures = 0
        self._last_error: str | None = None

    def open(self) -> None:
        self._connect_with_retries()
        self._opened = True
        self._start_time = time.monotonic()

    def close(self) -> None:
        if self._camera is not None:
            self._camera.close()
        self._camera = None
        self._opened = False

    def grab_frame(self) -> CameraFrame:
        if not self._opened:
            raise RuntimeError("managed camera is not open")

        attempts = max(0, self.config.reconnect_attempts) + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                camera = self._require_camera()
                frame = camera.grab_frame()
                if frame.image.size == 0:
                    raise RuntimeError("empty camera frame")
                self._received_frames += 1
                self._consecutive_failures = 0
                return frame
            except EOFError:
                raise
            except Exception as exc:  # noqa: BLE001 - camera runtime isolation boundary
                last_error = exc
                self._record_failure(exc)
                if attempt < attempts - 1:
                    self._sleep_before_reconnect()
                    self._connect_once()

        assert last_error is not None
        raise last_error

    def health(self) -> CameraHealth:
        return evaluate_camera_health(
            camera_id=self.config.camera_id,
            expected_fps=self.config.fps,
            measured_fps=self._measured_fps(),
            received_frames=self._received_frames,
            dropped_frames=self._dropped_frames,
            empty_frames=self._empty_frames,
            consecutive_failures=self._consecutive_failures,
            last_error=self._last_error,
        )

    def _connect_with_retries(self) -> None:
        attempts = max(0, self.config.reconnect_attempts) + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                self._connect_once()
                self._consecutive_failures = 0
                return
            except Exception as exc:  # noqa: BLE001 - camera startup isolation boundary
                last_error = exc
                self._record_failure(exc)
                if attempt < attempts - 1:
                    self._sleep_before_reconnect()
        assert last_error is not None
        raise last_error

    def _connect_once(self) -> None:
        if self._camera is not None:
            self._camera.close()
        self._camera = self.camera_factory()
        self._camera.open()

    def _require_camera(self) -> BaseCamera:
        if self._camera is None:
            self._connect_once()
        assert self._camera is not None
        return self._camera

    def _record_failure(self, exc: Exception) -> None:
        self._dropped_frames += 1
        self._consecutive_failures += 1
        self._last_error = f"{type(exc).__name__}: {exc}"
        if "empty camera frame" in str(exc):
            self._empty_frames += 1

    def _sleep_before_reconnect(self) -> None:
        interval_s = max(0, self.config.reconnect_interval_ms) / 1000.0
        if interval_s > 0:
            time.sleep(interval_s)

    def _measured_fps(self) -> float | None:
        if self._start_time is None or self._received_frames <= 0:
            return None
        elapsed_s = time.monotonic() - self._start_time
        if elapsed_s <= 0:
            return None
        return self._received_frames / elapsed_s
