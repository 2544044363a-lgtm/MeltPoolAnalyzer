"""Realtime pipeline controller skeleton.

This controller wires capture, inference, measurement, storage and UI queues
without depending on a specific industrial camera SDK or model backend.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event, Thread
import time
from typing import Any

from src.camera.base_camera import BaseCamera, CameraFrame
from src.camera.health import CameraHealth
from src.runtime.realtime import (
    BoundedLatestQueue,
    QueueStats,
    RealtimeQueueLayout,
    RealtimeWorker,
    StageTiming,
    create_default_realtime_queues,
)


@dataclass(frozen=True)
class CaptureTiming:
    captured_frames: int
    errors: int
    average_ms: float | None
    last_ms: float | None
    last_error: str | None


@dataclass(frozen=True)
class RealtimePipelineSnapshot:
    running: bool
    capture: CaptureTiming
    stages: dict[str, StageTiming]
    queues: dict[str, QueueStats]
    camera_health: CameraHealth | None = None


class RealtimePipelineController:
    """Start/stop realtime capture and processing workers."""

    def __init__(
        self,
        camera: BaseCamera,
        inference_handler: Callable[[CameraFrame], Any],
        measurement_handler: Callable[[Any], Any],
        storage_handler: Callable[[Any], None] | None = None,
        queues: RealtimeQueueLayout | None = None,
        capture_limit: int | None = None,
        capture_sleep_s: float = 0.0,
    ) -> None:
        self.camera = camera
        self.queues = queues or create_default_realtime_queues()
        self.inference_handler = inference_handler
        self.measurement_handler = measurement_handler
        self.storage_handler = storage_handler
        self.capture_limit = capture_limit
        self.capture_sleep_s = capture_sleep_s

        self._stop_event = Event()
        self._capture_thread: Thread | None = None
        self._captured_frames = 0
        self._capture_errors = 0
        self._capture_total_ms = 0.0
        self._capture_last_ms: float | None = None
        self._capture_last_error: str | None = None

        self._inference_worker = RealtimeWorker(
            "inference",
            self.queues.capture_to_inference,
            self.inference_handler,
            self.queues.inference_to_measurement,
        )
        self._measurement_worker = RealtimeWorker(
            "measurement",
            self.queues.inference_to_measurement,
            self._handle_measurement,
            self.queues.measurement_to_storage,
        )
        self._storage_worker = RealtimeWorker(
            "storage",
            self.queues.measurement_to_storage,
            self._handle_storage,
            None,
        )

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._inference_worker.start()
        self._measurement_worker.start()
        self._storage_worker.start()
        self._capture_thread = Thread(target=self._capture_loop, name="meltpool-capture", daemon=True)
        self._capture_thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def join(self, timeout: float | None = None) -> None:
        deadline = None if timeout is None else time.monotonic() + timeout
        self._join_thread(self._capture_thread, deadline)
        self._inference_worker.stop()
        self._inference_worker.join(self._remaining_timeout(deadline))
        self._measurement_worker.stop()
        self._measurement_worker.join(self._remaining_timeout(deadline))
        self._storage_worker.stop()
        self._storage_worker.join(self._remaining_timeout(deadline))

    @property
    def is_running(self) -> bool:
        return self._capture_thread is not None and self._capture_thread.is_alive()

    def snapshot(self) -> RealtimePipelineSnapshot:
        capture_average = self._capture_total_ms / self._captured_frames if self._captured_frames else None
        return RealtimePipelineSnapshot(
            running=self.is_running,
            capture=CaptureTiming(
                captured_frames=self._captured_frames,
                errors=self._capture_errors,
                average_ms=capture_average,
                last_ms=self._capture_last_ms,
                last_error=self._capture_last_error,
            ),
            stages={
                "inference": self._inference_worker.snapshot(),
                "measurement": self._measurement_worker.snapshot(),
                "storage": self._storage_worker.snapshot(),
            },
            queues=self.queues.stats(),
            camera_health=self._camera_health(),
        )

    def _capture_loop(self) -> None:
        try:
            self.camera.open()
            while not self._stop_event.is_set():
                if self.capture_limit is not None and self._captured_frames >= self.capture_limit:
                    break
                start = time.perf_counter()
                try:
                    frame = self.camera.grab_frame()
                except EOFError:
                    break
                except Exception as exc:  # noqa: BLE001 - capture isolation boundary
                    self._capture_errors += 1
                    self._capture_last_error = f"{type(exc).__name__}: {exc}"
                    if self.capture_sleep_s > 0:
                        time.sleep(self.capture_sleep_s)
                    continue

                elapsed_ms = (time.perf_counter() - start) * 1000.0
                self._captured_frames += 1
                self._capture_total_ms += elapsed_ms
                self._capture_last_ms = elapsed_ms
                self.queues.capture_to_inference.put(frame)
                if self.capture_sleep_s > 0:
                    time.sleep(self.capture_sleep_s)
        finally:
            self.camera.close()

    def _handle_measurement(self, item: Any) -> Any:
        result = self.measurement_handler(item)
        self.queues.measurement_to_ui.put(result)
        return result

    def _handle_storage(self, item: Any) -> None:
        if self.storage_handler is not None:
            self.storage_handler(item)
        return None

    @staticmethod
    def _remaining_timeout(deadline: float | None) -> float | None:
        if deadline is None:
            return None
        return max(0.0, deadline - time.monotonic())

    def _join_thread(self, thread: Thread | None, deadline: float | None) -> None:
        if thread is not None:
            thread.join(self._remaining_timeout(deadline))

    def _camera_health(self) -> CameraHealth | None:
        health_provider = getattr(self.camera, "health", None)
        if callable(health_provider):
            return health_provider()
        return None
