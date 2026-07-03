"""Realtime execution bridge for offline image/video sources.

This module lets recorded images and videos run through the realtime
controller. It is a practical rehearsal path before real camera SDK and
model backends are installed on site.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
from pathlib import Path
from threading import Lock

from src.camera.base_camera import BaseCamera, CameraFrame
from src.camera.image_folder_source import IMAGE_SUFFIXES, ImageFolderSource
from src.camera.video_source import VideoSource
from src.data.database import Database
from src.pipeline.offline import FrameProcessResult, OfflineDetectionPipeline, load_pipeline_config
from src.runtime.controller import RealtimePipelineController, RealtimePipelineSnapshot


@dataclass(frozen=True)
class RealtimeSourceSummary:
    source: str
    captured_frames: int
    processed_frames: int
    saved_records: int
    status_counts: dict[str, int]
    database_path: Path
    overlay_dir: Path | None
    summary_path: Path | None
    snapshot: RealtimePipelineSnapshot


class RealtimeOfflinePipelineRunner:
    """Run the current detector through realtime controller stages."""

    def __init__(
        self,
        source: str,
        database: Database,
        limit: int | None = None,
        save_overlays: bool = False,
        summary_dir: str | Path = "output/exports",
    ) -> None:
        self.source = source
        self.database = database
        self.limit = limit
        self.save_overlays = save_overlays
        self.summary_dir = Path(summary_dir)
        self.pipeline = OfflineDetectionPipeline(
            config=load_pipeline_config(),
            database=database,
            create_overlay=save_overlays,
            save_overlays=save_overlays,
        )
        self.status_counts: dict[str, int] = {}
        self.saved_records = 0
        self._lock = Lock()

    def run(self, timeout: float | None = None) -> RealtimeSourceSummary:
        controller = RealtimePipelineController(
            camera=create_camera_source(self.source),
            inference_handler=self._pass_camera_frame,
            measurement_handler=self._process_camera_frame,
            storage_handler=self._record_storage_result,
            capture_limit=self.limit,
        )
        controller.start()
        controller.join(timeout=timeout)
        snapshot = controller.snapshot()
        processed_frames = snapshot.stages["measurement"].processed
        summary = RealtimeSourceSummary(
            source=self.source,
            captured_frames=snapshot.capture.captured_frames,
            processed_frames=processed_frames,
            saved_records=self.saved_records,
            status_counts=dict(self.status_counts),
            database_path=self.database.path,
            overlay_dir=self.pipeline.overlay_dir if self.save_overlays else None,
            summary_path=None,
            snapshot=snapshot,
        )
        summary_path = write_realtime_summary(summary, self.summary_dir)
        return RealtimeSourceSummary(
            source=summary.source,
            captured_frames=summary.captured_frames,
            processed_frames=summary.processed_frames,
            saved_records=summary.saved_records,
            status_counts=summary.status_counts,
            database_path=summary.database_path,
            overlay_dir=summary.overlay_dir,
            summary_path=summary_path,
            snapshot=summary.snapshot,
        )

    @staticmethod
    def _pass_camera_frame(frame: CameraFrame) -> CameraFrame:
        return frame

    def _process_camera_frame(self, frame: CameraFrame) -> FrameProcessResult:
        return self.pipeline.process_frame(frame.image, frame.frame_number)

    def _record_storage_result(self, result: FrameProcessResult) -> None:
        status = result.record.status.value
        with self._lock:
            self.saved_records += 1
            self.status_counts[status] = self.status_counts.get(status, 0) + 1


def create_camera_source(source: str) -> BaseCamera:
    path = Path(source)
    if path.exists() and (path.is_dir() or path.suffix.lower() in IMAGE_SUFFIXES):
        return ImageFolderSource(path)
    return VideoSource(source)


def run_realtime_source(
    source: str,
    database: Database,
    limit: int | None = None,
    save_overlays: bool = False,
    summary_dir: str | Path = "output/exports",
    timeout: float | None = None,
) -> RealtimeSourceSummary:
    runner = RealtimeOfflinePipelineRunner(
        source=source,
        database=database,
        limit=limit,
        save_overlays=save_overlays,
        summary_dir=summary_dir,
    )
    return runner.run(timeout=timeout)


def write_realtime_summary(summary: RealtimeSourceSummary, summary_dir: str | Path = "output/exports") -> Path:
    output_dir = Path(summary_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"realtime_summary_{timestamp}.json"
    data = {
        "source": summary.source,
        "captured_frames": summary.captured_frames,
        "processed_frames": summary.processed_frames,
        "saved_records": summary.saved_records,
        "status_counts": summary.status_counts,
        "database_path": str(summary.database_path),
        "overlay_dir": str(summary.overlay_dir) if summary.overlay_dir else None,
        "capture": {
            "errors": summary.snapshot.capture.errors,
            "average_ms": summary.snapshot.capture.average_ms,
            "last_ms": summary.snapshot.capture.last_ms,
            "last_error": summary.snapshot.capture.last_error,
        },
        "camera_health": _camera_health_to_dict(summary.snapshot.camera_health),
        "stages": {
            name: {
                "processed": timing.processed,
                "errors": timing.errors,
                "average_ms": timing.average_ms,
                "last_ms": timing.last_ms,
                "last_error": timing.last_error,
            }
            for name, timing in summary.snapshot.stages.items()
        },
        "queues": {
            name: {
                "max_size": stats.max_size,
                "current_size": stats.current_size,
                "pushed": stats.pushed,
                "popped": stats.popped,
                "dropped_oldest": stats.dropped_oldest,
            }
            for name, stats in summary.snapshot.queues.items()
        },
        "generated_at": datetime.now(UTC).isoformat(),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _camera_health_to_dict(health) -> dict[str, object] | None:
    if health is None:
        return None
    return {
        "camera_id": health.camera_id,
        "state": health.state.value,
        "expected_fps": health.expected_fps,
        "measured_fps": health.measured_fps,
        "received_frames": health.received_frames,
        "dropped_frames": health.dropped_frames,
        "empty_frames": health.empty_frames,
        "consecutive_failures": health.consecutive_failures,
        "last_error": health.last_error,
        "drop_rate": health.drop_rate,
        "fps_ratio": health.fps_ratio,
    }
