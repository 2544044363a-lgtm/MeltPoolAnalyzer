"""Melt pool geometry measurement."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from src.types import Calibration, PoolGeometry

try:
    import cv2
except ImportError:  # pragma: no cover - exercised only on minimal environments
    cv2 = None  # type: ignore[assignment]


def _foreground_points(mask: np.ndarray) -> np.ndarray:
    if mask.ndim != 2:
        raise ValueError("mask must be a 2D array")
    points_yx = np.argwhere(mask > 0)
    if points_yx.size == 0:
        raise ValueError("mask is empty")
    return points_yx[:, [1, 0]].astype(np.float32)


def _measure_with_cv2(mask: np.ndarray) -> tuple[float, float, float, float, float, float, float]:
    contours, _ = cv2.findContours(  # type: ignore[union-attr]
        (mask > 0).astype(np.uint8) * 255,
        cv2.RETR_EXTERNAL,  # type: ignore[union-attr]
        cv2.CHAIN_APPROX_SIMPLE,  # type: ignore[union-attr]
    )
    if not contours:
        raise ValueError("mask has no contour")

    contour = max(contours, key=cv2.contourArea)  # type: ignore[union-attr]
    area_px = float(cv2.contourArea(contour))  # type: ignore[union-attr]
    perimeter_px = float(cv2.arcLength(contour, True))  # type: ignore[union-attr]
    (center_x, center_y), (side_a, side_b), angle_deg = cv2.minAreaRect(contour)  # type: ignore[union-attr]

    short_side = float(min(side_a, side_b))
    long_side = float(max(side_a, side_b))
    return short_side, long_side, area_px, perimeter_px, float(center_x), float(center_y), float(angle_deg)


def _measure_fallback(mask: np.ndarray) -> tuple[float, float, float, float, float, float, float]:
    points = _foreground_points(mask)
    center = points.mean(axis=0)
    centered = points - center
    cov = np.cov(centered.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvecs = eigvecs[:, order]
    rotated = centered @ eigvecs
    spans = rotated.max(axis=0) - rotated.min(axis=0) + 1.0
    long_side = float(max(spans))
    short_side = float(min(spans))
    area_px = float(points.shape[0])
    perimeter_px = float(2.0 * (short_side + long_side))
    angle_deg = float(math.degrees(math.atan2(eigvecs[1, 0], eigvecs[0, 0])))
    return short_side, long_side, area_px, perimeter_px, float(center[0]), float(center[1]), angle_deg


def measure_pool(mask: np.ndarray, calibration: Calibration | None = None) -> PoolGeometry:
    """Measure melt pool geometry from a binary mask.

    Width is defined as the shorter side of the rotated minimum-area rectangle,
    and height/length is the longer side. When a weld coordinate system is
    available, production code can map these sides to seam-normal and seam-
    tangent directions.
    """

    calibration = calibration or Calibration()
    normalized = (mask > 0).astype(np.uint8)

    if cv2 is not None:
        width_px, height_px, area_px, perimeter_px, center_x, center_y, angle_deg = _measure_with_cv2(normalized)
    else:
        width_px, height_px, area_px, perimeter_px, center_x, center_y, angle_deg = _measure_fallback(normalized)

    circularity = 0.0
    if perimeter_px > 0:
        circularity = float(4.0 * math.pi * area_px / (perimeter_px * perimeter_px))

    aspect_ratio = float(height_px / width_px) if width_px > 0 else 0.0

    return PoolGeometry(
        width_px=width_px,
        height_px=height_px,
        area_px=area_px,
        perimeter_px=perimeter_px,
        center_x=center_x,
        center_y=center_y,
        circularity=circularity,
        aspect_ratio=aspect_ratio,
        angle_deg=angle_deg,
        width_mm=calibration.px_to_mm(width_px),
        height_mm=calibration.px_to_mm(height_px),
        area_mm2=calibration.px2_to_mm2(area_px),
    )


def geometry_to_dict(geometry: PoolGeometry) -> dict[str, Any]:
    return {
        "width_px": geometry.width_px,
        "height_px": geometry.height_px,
        "area_px": geometry.area_px,
        "perimeter_px": geometry.perimeter_px,
        "center_x": geometry.center_x,
        "center_y": geometry.center_y,
        "circularity": geometry.circularity,
        "aspect_ratio": geometry.aspect_ratio,
        "angle_deg": geometry.angle_deg,
        "width_mm": geometry.width_mm,
        "height_mm": geometry.height_mm,
        "area_mm2": geometry.area_mm2,
    }

