from __future__ import annotations

import numpy as np
import pytest

from src.data.database import Database
from src.pipeline.offline import OfflineDetectionPipeline, PipelineConfig, run_source
from src.types import Calibration, WeldLine

cv2 = pytest.importorskip("cv2")


def test_offline_pipeline_processes_frame_and_writes_database(tmp_path):
    db = Database(tmp_path / "pipeline.db")
    db.initialize()
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    frame[50:75, 70:110] = 255
    config = PipelineConfig(
        calibration=Calibration(pixel_size_mm=0.01, calibration_version="calib-test"),
        weld_line=WeldLine(0, 60, 159, 60),
        recipe_id="recipe-test",
        recipe_version="recipe-v1",
        model_path=None,
        model_manifest_path=None,
        model_version="threshold-test",
        camera_id="offline-test",
    )
    pipeline = OfflineDetectionPipeline(config=config, database=db)

    result = pipeline.process_frame(frame, frame_number=1)

    assert result.record.frame_number == 1
    assert result.geometry.area_px > 0
    assert result.record.deviation is not None
    assert db.count_records() == 1


def test_offline_pipeline_deviation_without_weld_center_tracker(tmp_path):
    db = Database(tmp_path / "pipeline.db")
    db.initialize()
    config = PipelineConfig(
        calibration=Calibration(pixel_size_mm=0.01, calibration_version="calib-test"),
        weld_line=WeldLine(0, 40, 159, 40),
        recipe_id="recipe-test",
        recipe_version="recipe-v1",
        model_path=None,
        model_manifest_path=None,
        model_version="threshold-test",
        camera_id="offline-test",
    )
    pipeline = OfflineDetectionPipeline(config=config, database=db)

    centers = [20, 30, 60]
    results = []
    for frame_number, center_x in enumerate(centers, start=1):
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        frame[55:65, center_x - 5:center_x + 5] = 255
        results.append(pipeline.process_frame(frame, frame_number=frame_number))

    deviation = results[-1].record.deviation

    assert deviation is not None
    assert deviation.pool_center is not None
    assert deviation.signed_deviation_px == pytest.approx(-19.5)
    assert deviation.signed_deviation_mm == pytest.approx(-0.195)
    assert db.count_records() == 3


def test_run_source_can_render_without_persisting_records(tmp_path):
    image_path = tmp_path / "frame.png"
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    frame[40:80, 55:105] = 255
    cv2.imwrite(str(image_path), frame)

    db = Database(tmp_path / "offline.db")
    db.initialize()
    video_path = tmp_path / "overlay.mp4"

    summary = run_source(
        str(image_path),
        database=db,
        export_video=video_path,
        summary_dir=tmp_path,
        persist_records=False,
    )

    assert summary.processed_frames == 1
    assert summary.saved_records == 0
    assert summary.video_path == video_path
    assert video_path.exists()
    assert db.count_records() == 0
