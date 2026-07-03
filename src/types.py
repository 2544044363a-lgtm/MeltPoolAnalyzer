"""Shared typed data structures for the melt pool analyzer."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    GOOD = "GOOD"
    WARNING = "WARNING"
    NG = "NG"
    ERROR = "ERROR"


@dataclass(frozen=True)
class Calibration:
    """Calibration parameters used for pixel-to-metric conversion."""

    pixel_size_mm: float | None = None
    calibration_version: str = "un calibrated"
    camera_matrix: list[list[float]] | None = None
    distortion_coefficients: list[float] | None = None

    @property
    def is_metric_enabled(self) -> bool:
        return self.pixel_size_mm is not None and self.pixel_size_mm > 0

    def px_to_mm(self, value_px: float) -> float | None:
        if not self.is_metric_enabled:
            return None
        return value_px * float(self.pixel_size_mm)

    def px2_to_mm2(self, value_px2: float) -> float | None:
        if not self.is_metric_enabled:
            return None
        scale = float(self.pixel_size_mm)
        return value_px2 * scale * scale


@dataclass(frozen=True)
class PoolGeometry:
    width_px: float
    height_px: float
    area_px: float
    perimeter_px: float
    center_x: float
    center_y: float
    circularity: float
    aspect_ratio: float
    angle_deg: float
    width_mm: float | None = None
    height_mm: float | None = None
    area_mm2: float | None = None


@dataclass(frozen=True)
class PoolMetrics:
    """Derived per-pool trend metrics."""

    centroid_offset_px: float
    centroid_offset_mm: float | None
    left_right_area_diff_px2: float
    left_right_area_diff_mm2: float | None
    area_sliding_variance: float
    area_fluctuation_percent: float


@dataclass(frozen=True)
class PoolInstance:
    """Current-frame melt-pool display instance.

    ``pool_id`` is a frame-local display index, not a stable tracking id.
    """

    pool_id: int
    mask: Any
    confidence: float
    geometry: PoolGeometry
    deviation: "DeviationResult | None"
    status: Status
    metrics: PoolMetrics


@dataclass(frozen=True)
class WeldLine:
    """Straight weld line represented by two image points."""

    x1: float
    y1: float
    x2: float
    y2: float
    line_version: str = "default"


@dataclass(frozen=True)
class DeviationResult:
    deviation_px: float
    signed_deviation_px: float
    deviation_mm: float | None
    direction: str
    line_coefficients: tuple[float, float, float]
    signed_deviation_mm: float | None = None
    weld_center: tuple[float, float] | None = None
    pool_center: tuple[float, float] | None = None
    predicted_center: tuple[float, float] | None = None


@dataclass(frozen=True)
class StabilityMetric:
    mean: float
    std: float
    cv: float | None
    value_range: float


@dataclass(frozen=True)
class StabilityResult:
    status: Status
    window_size: int
    metrics: dict[str, StabilityMetric]
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AnomalyResult:
    status: Status
    codes: list[str]
    valid_flag: bool


@dataclass(frozen=True)
class JudgmentResult:
    status: Status
    codes: list[str]
    message: str


@dataclass(frozen=True)
class DetectionRecord:
    timestamp: str
    frame_number: int
    camera_id: str
    recipe_id: str
    geometry: PoolGeometry
    deviation: DeviationResult | None
    confidence: float
    status: Status
    anomaly_codes: list[str]
    software_version: str
    model_version: str
    calibration_version: str
    recipe_version: str
    screenshot_path: str | None = None
    video_clip_path: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
