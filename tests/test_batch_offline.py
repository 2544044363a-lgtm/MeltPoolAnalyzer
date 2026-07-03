from __future__ import annotations

import numpy as np

from src.data.database import Database
from src.pipeline.offline import run_source


def test_run_source_processes_image_directory(tmp_path):
    cv2 = __import__("cv2")
    image_dir = tmp_path / "images"
    image_dir.mkdir()
    for index in range(2):
        image = np.zeros((120, 160, 3), dtype=np.uint8)
        image[50:75, 70 + index : 110 + index] = 255
        cv2.imwrite(str(image_dir / f"frame_{index}.png"), image)

    db = Database(tmp_path / "batch.db")
    db.initialize()
    summary = run_source(
        source=str(image_dir),
        database=db,
        limit=None,
        save_overlays=True,
        export_video=tmp_path / "exports" / "result_detection.mp4",
        summary_dir=tmp_path / "exports",
    )

    assert summary.processed_frames == 2
    assert summary.saved_records == 2
    assert db.count_records() == 2
    assert summary.summary_path is not None
    assert summary.summary_path.exists()
    assert summary.video_path is not None
    assert summary.video_path.exists()
