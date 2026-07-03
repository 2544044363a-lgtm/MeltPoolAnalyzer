from __future__ import annotations

from src.measurement.deviation import point_to_line_deviation, project_point_to_line
from src.measurement.weld_center import WeldCenterDisplayTracker
from src.types import Calibration, PoolGeometry, WeldLine


def _geometry(x: float, y: float) -> PoolGeometry:
    return PoolGeometry(
        width_px=10.0,
        height_px=20.0,
        area_px=200.0,
        perimeter_px=60.0,
        center_x=x,
        center_y=y,
        circularity=0.8,
        aspect_ratio=2.0,
        angle_deg=0.0,
    )


def test_point_projection_supports_horizontal_vertical_and_diagonal_lines():
    assert project_point_to_line(3.0, 4.0, WeldLine(0.0, 2.0, 10.0, 2.0)) == (3.0, 2.0)
    assert project_point_to_line(3.0, 4.0, WeldLine(1.0, 0.0, 1.0, 10.0)) == (1.0, 4.0)

    diagonal = project_point_to_line(2.0, 0.0, WeldLine(0.0, 0.0, 10.0, 10.0))

    assert diagonal == (1.0, 1.0)


def test_tracker_uses_current_projection_until_prediction_has_history():
    tracker = WeldCenterDisplayTracker(window_size=10)

    weld_center, predicted, status = tracker.update(_geometry(5.0, 8.0), WeldLine(0.0, 0.0, 10.0, 0.0))

    assert weld_center == (5.0, 0.0)
    assert predicted == (5.0, 8.0)
    assert status == "calibrated"


def test_tracker_prediction_changes_weld_center_without_changing_current_deviation():
    tracker = WeldCenterDisplayTracker(window_size=10)
    line = WeldLine(0.0, 0.0, 20.0, 0.0)
    calibration = Calibration(pixel_size_mm=0.1)

    tracker.update(_geometry(1.0, 8.0), line)
    tracker.update(_geometry(3.0, 8.0), line)
    weld_center, predicted, status = tracker.update(_geometry(9.0, 8.0), line)
    deviation = point_to_line_deviation(9.0, 8.0, line, calibration)

    assert status == "predicting"
    assert predicted == (5.0, 8.0)
    assert weld_center == (5.0, 0.0)
    assert deviation.signed_deviation_px == -8.0
    assert deviation.signed_deviation_mm == -0.8
