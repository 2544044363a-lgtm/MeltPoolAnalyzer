from __future__ import annotations

import numpy as np
import pytest

from src.data.database import Database
from src.pipeline.realtime import create_camera_source, run_realtime_source

cv2 = pytest.importorskip("cv2")


def test_realtime_source_processes_image_folder_and_writes_database(tmp_path):
    image_dir = tmp_path / "images"
    image_dir.mkdir()
    for index in range(3):
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        frame[48:75, 70 + index : 112 + index] = 255
        cv2.imwrite(str(image_dir / f"frame_{index:03d}.png"), frame)

    db = Database(tmp_path / "realtime.db")
    db.initialize()

    summary = run_realtime_source(
        source=str(image_dir),
        database=db,
        limit=2,
        save_overlays=False,
        summary_dir=tmp_path,
        timeout=2,
    )

    assert summary.captured_frames == 2
    assert summary.processed_frames == 2
    assert summary.saved_records == 2
    assert sum(summary.status_counts.values()) == 2
    assert db.count_records() == 2
    assert summary.summary_path is not None
    assert summary.summary_path.exists()
    assert summary.snapshot.stages["inference"].processed == 2
    assert summary.snapshot.stages["measurement"].processed == 2
    assert summary.snapshot.stages["storage"].processed == 2
    assert summary.snapshot.queues["measurement_to_storage"].dropped_oldest == 0


def test_create_camera_source_uses_image_source_for_image_paths(tmp_path):
    image_path = tmp_path / "frame.png"
    cv2.imwrite(str(image_path), np.zeros((10, 10, 3), dtype=np.uint8))

    camera = create_camera_source(str(image_path))

    assert camera.__class__.__name__ == "ImageFolderSource"
