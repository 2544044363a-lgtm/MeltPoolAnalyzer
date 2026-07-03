from __future__ import annotations

import time

import numpy as np

from src.camera.base_camera import BaseCamera, CameraFrame
from src.runtime.controller import RealtimePipelineController


class MockCamera(BaseCamera):
    def __init__(self, frame_count: int = 3, fail_first: bool = False) -> None:
        self.frame_count = frame_count
        self.fail_first = fail_first
        self.opened = False
        self.closed = False
        self._next_frame = 0
        self._failed = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.closed = True

    def grab_frame(self) -> CameraFrame:
        if self.fail_first and not self._failed:
            self._failed = True
            raise RuntimeError("temporary camera timeout")
        if self._next_frame >= self.frame_count:
            raise EOFError("end")
        self._next_frame += 1
        image = np.full((8, 8), self._next_frame, dtype=np.uint8)
        return CameraFrame(image=image, frame_number=self._next_frame, timestamp_ns=time.perf_counter_ns())


def test_realtime_controller_processes_mock_camera_frames():
    stored: list[dict[str, int]] = []
    camera = MockCamera(frame_count=4)
    controller = RealtimePipelineController(
        camera=camera,
        inference_handler=lambda frame: {"frame_number": frame.frame_number, "value": int(frame.image[0, 0])},
        measurement_handler=lambda item: {"frame_number": item["frame_number"], "value": item["value"] * 10},
        storage_handler=stored.append,
        capture_limit=4,
    )

    controller.start()
    controller.join(timeout=2)
    snapshot = controller.snapshot()

    assert camera.opened is True
    assert camera.closed is True
    assert snapshot.running is False
    assert snapshot.capture.captured_frames == 4
    assert snapshot.stages["inference"].processed == 4
    assert snapshot.stages["measurement"].processed == 4
    assert snapshot.stages["storage"].processed == 4
    assert {item["value"] for item in stored} == {10, 20, 30, 40}


def test_realtime_controller_forwards_measurement_results_to_ui_queue():
    camera = MockCamera(frame_count=2)
    controller = RealtimePipelineController(
        camera=camera,
        inference_handler=lambda frame: frame.frame_number,
        measurement_handler=lambda frame_number: {"frame_number": frame_number},
        capture_limit=2,
    )

    controller.start()
    controller.join(timeout=2)

    ui_results = {
        controller.queues.measurement_to_ui.get(timeout=0.01)["frame_number"],
        controller.queues.measurement_to_ui.get(timeout=0.01)["frame_number"],
    }
    assert ui_results == {1, 2}


def test_realtime_controller_records_capture_errors_and_recovers():
    camera = MockCamera(frame_count=2, fail_first=True)
    controller = RealtimePipelineController(
        camera=camera,
        inference_handler=lambda frame: frame.frame_number,
        measurement_handler=lambda frame_number: frame_number,
        capture_limit=2,
    )

    controller.start()
    controller.join(timeout=2)
    snapshot = controller.snapshot()

    assert snapshot.capture.errors == 1
    assert snapshot.capture.captured_frames == 2
    assert snapshot.capture.last_error is not None
    assert "RuntimeError" in snapshot.capture.last_error


def test_realtime_controller_stop_is_idempotent():
    camera = MockCamera(frame_count=1)
    controller = RealtimePipelineController(
        camera=camera,
        inference_handler=lambda frame: frame,
        measurement_handler=lambda frame: frame,
        capture_limit=1,
    )

    controller.start()
    controller.stop()
    controller.stop()
    controller.join(timeout=2)

    assert controller.snapshot().running is False
