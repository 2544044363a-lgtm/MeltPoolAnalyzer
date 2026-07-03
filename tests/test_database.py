from __future__ import annotations

from datetime import UTC, datetime

from src.data.database import Database
from src.measurement.deviation import point_to_line_deviation
from src.types import Calibration, DetectionRecord, PoolGeometry, Status, WeldLine


def test_database_insert_detection(tmp_path):
    db = Database(tmp_path / "test.db")
    db.initialize()
    calibration = Calibration(pixel_size_mm=0.01, calibration_version="calib-test")
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)
    deviation = point_to_line_deviation(5, 7, WeldLine(0, 0, 10, 0), calibration)
    record = DetectionRecord(
        timestamp=datetime.now(UTC).isoformat(),
        frame_number=1,
        camera_id="mock",
        recipe_id="default",
        geometry=geometry,
        deviation=deviation,
        confidence=0.95,
        status=Status.GOOD,
        anomaly_codes=[],
        software_version="test",
        model_version="model-test",
        calibration_version="calib-test",
        recipe_version="recipe-test",
    )

    row_id = db.insert_detection(record)

    assert row_id == 1
    assert db.count_records() == 1
    with db.connect() as conn:
        row = conn.execute("SELECT deviation_px, deviation_mm FROM inspection_records").fetchone()
    assert row["deviation_px"] == -7.0
    assert row["deviation_mm"] == -0.07
