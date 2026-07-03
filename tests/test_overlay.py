from __future__ import annotations

import numpy as np
import pytest

from src.pipeline.offline import _format_signed_deviation_text, draw_overlay
from src.types import DeviationResult, PoolGeometry


cv2 = pytest.importorskip("cv2")


STATUS_COLORS = {
    "GOOD": (0, 180, 0),
    "WARNING": (0, 220, 220),
    "NG": (0, 0, 255),
}


def _geometry() -> PoolGeometry:
    return PoolGeometry(
        width_px=40.0,
        height_px=40.0,
        area_px=1600.0,
        perimeter_px=160.0,
        center_x=220.0,
        center_y=140.0,
        circularity=0.8,
        aspect_ratio=1.0,
        angle_deg=0.0,
    )


def _mask() -> np.ndarray:
    mask = np.zeros((240, 320), dtype=np.uint8)
    mask[120:160, 200:240] = 255
    return mask


def _deviation_on_row(y: float = 150.0) -> DeviationResult:
    return DeviationResult(
        deviation_px=10.0,
        signed_deviation_px=10.0,
        deviation_mm=0.1,
        direction="positive",
        line_coefficients=(0.0, 1.0, -y),
        signed_deviation_mm=0.1,
        weld_center=(220.0, y),
        pool_center=(220.0, 140.0),
    )


@pytest.mark.parametrize("status", ["GOOD", "WARNING", "NG"])
def test_draw_overlay_uses_status_color_for_box_only(status):
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    overlay = draw_overlay(frame, _mask(), _geometry(), status)
    color = STATUS_COLORS[status]

    assert tuple(overlay[120, 200]) == color
    assert tuple(overlay[132, 170]) == (0, 0, 0)
    assert tuple(overlay[148, 170]) == (0, 0, 0)


def test_draw_overlay_does_not_draw_full_weld_baseline_when_deviation_exists():
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    overlay = draw_overlay(
        frame,
        _mask(),
        _geometry(),
        "WARNING",
        deviation=_deviation_on_row(150.0),
    )
    color = np.array(STATUS_COLORS["WARNING"], dtype=np.uint8)
    row_matches = np.all(overlay[150] == color, axis=1)

    assert int(row_matches.sum()) < 20


def test_draw_overlay_draws_bounding_box_and_center_circle():
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    overlay = draw_overlay(
        frame,
        _mask(),
        _geometry(),
        "WARNING",
        deviation=_deviation_on_row(150.0),
    )

    # The bounding box edge (left side) should have the status color
    assert tuple(overlay[120, 200]) == (0, 220, 220)
    # The melt pool center point is drawn as a green filled circle
    # geometry center is (220, 140); the circle is radius 4, filled green (0, 255, 0)
    assert tuple(overlay[140, 220]) == (0, 255, 0)


def test_format_signed_deviation_text_uses_signed_px_and_mm():
    text = _format_signed_deviation_text(_deviation_on_row())

    assert text == "10.00px/0.100mm"


def test_format_signed_deviation_text_falls_back_when_deviation_missing():
    assert _format_signed_deviation_text(None) == "--"
