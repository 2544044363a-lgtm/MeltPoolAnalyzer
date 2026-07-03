from __future__ import annotations

from src.analysis.anomaly import AnomalyDetector, AnomalyThresholds
from src.types import PoolGeometry, Status


def _geometry(area: float, center_x: float = 10.0) -> PoolGeometry:
    return PoolGeometry(
        width_px=10,
        height_px=20,
        area_px=area,
        perimeter_px=60,
        center_x=center_x,
        center_y=10,
        circularity=0.5,
        aspect_ratio=2,
        angle_deg=0,
    )


def test_anomaly_detects_area_jump():
    detector = AnomalyDetector(AnomalyThresholds(area_jump_ratio=0.2))
    status, codes, valid = detector.update(_geometry(100))
    assert status == Status.GOOD
    assert valid

    status, codes, valid = detector.update(_geometry(140))
    assert status == Status.WARNING
    assert "AREA_JUMP" in codes
    assert not valid

