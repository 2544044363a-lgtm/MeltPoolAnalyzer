"""Weld seam deviation measurement."""

from __future__ import annotations

import math

from src.types import Calibration, DeviationResult, WeldLine


def line_coefficients(line: WeldLine) -> tuple[float, float, float]:
    """Return A, B, C for the line equation A*x + B*y + C = 0."""

    dx = line.x2 - line.x1
    dy = line.y2 - line.y1
    if dx == 0 and dy == 0:
        raise ValueError("weld line points must be different")
    a = dy
    b = -dx
    c = dx * line.y1 - dy * line.x1
    return float(a), float(b), float(c)


def point_to_line_deviation(
    x0: float,
    y0: float,
    line: WeldLine,
    calibration: Calibration | None = None,
) -> DeviationResult:
    """Calculate signed perpendicular distance from the current pool center.

    ``signed_deviation_px/mm`` is the quality-control value: it is always
    measured from the current melt-pool center to the calibrated weld line.
    Display-only weld-center projection data is attached by the pipeline.
    """

    calibration = calibration or Calibration()
    a, b, c = line_coefficients(line)
    denominator = math.sqrt(a * a + b * b)
    signed = (a * x0 + b * y0 + c) / denominator
    absolute = abs(signed)
    direction = "ON_LINE"
    if signed > 0:
        direction = "LEFT_OR_UP"
    elif signed < 0:
        direction = "RIGHT_OR_DOWN"

    return DeviationResult(
        deviation_px=float(absolute),
        signed_deviation_px=float(signed),
        deviation_mm=calibration.px_to_mm(absolute),
        direction=direction,
        line_coefficients=(a, b, c),
        signed_deviation_mm=calibration.px_to_mm(signed),
        pool_center=(float(x0), float(y0)),
    )


def project_point_to_line(x0: float, y0: float, line: WeldLine) -> tuple[float, float]:
    """Return the orthogonal projection of a point onto a weld line."""

    dx = line.x2 - line.x1
    dy = line.y2 - line.y1
    denominator = dx * dx + dy * dy
    if denominator == 0:
        raise ValueError("weld line points must be different")
    t = ((x0 - line.x1) * dx + (y0 - line.y1) * dy) / denominator
    return float(line.x1 + t * dx), float(line.y1 + t * dy)


def with_display_weld_center(
    deviation: DeviationResult,
    weld_center: tuple[float, float] | None,
    predicted_center: tuple[float, float] | None,
) -> DeviationResult:
    """Return a copy with display-only weld-center metadata attached."""

    return DeviationResult(
        deviation_px=deviation.deviation_px,
        signed_deviation_px=deviation.signed_deviation_px,
        deviation_mm=deviation.deviation_mm,
        direction=deviation.direction,
        line_coefficients=deviation.line_coefficients,
        signed_deviation_mm=deviation.signed_deviation_mm,
        weld_center=weld_center,
        pool_center=deviation.pool_center,
        predicted_center=predicted_center,
    )
