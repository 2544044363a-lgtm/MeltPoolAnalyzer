from __future__ import annotations

import math

from src.measurement.deviation import point_to_line_deviation
from src.measurement.geometry import measure_pool
from src.types import WeldLine


def test_measure_pool_returns_metric_values(rectangle_mask, metric_calibration):
    geometry = measure_pool(rectangle_mask, metric_calibration)

    assert geometry.width_px > 0
    assert geometry.height_px > geometry.width_px
    assert geometry.area_px > 0
    assert geometry.width_mm is not None
    assert math.isclose(geometry.width_mm, geometry.width_px * 0.01, rel_tol=1e-6)


def test_point_to_line_deviation_uses_perpendicular_distance(metric_calibration):
    line = WeldLine(x1=0, y1=0, x2=10, y2=0)
    result = point_to_line_deviation(5, 3, line, metric_calibration)

    assert math.isclose(result.deviation_px, 3.0)
    assert math.isclose(result.deviation_mm or 0, 0.03)
    assert math.isclose(result.signed_deviation_px, -3.0)
    assert math.isclose(result.signed_deviation_mm or 0, -0.03)
    assert result.pool_center == (5.0, 3.0)
