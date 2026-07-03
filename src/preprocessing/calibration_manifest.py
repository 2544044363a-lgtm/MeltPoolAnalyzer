"""Calibration manifest loading and validation.

Industrial measurement depends on knowing which calibration produced each
metric value. This module keeps calibration metadata, weld baseline and
pixel-to-mm scale in one validated handoff contract.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from src.types import Calibration, WeldLine


VALID_DISTORTION_LENGTHS = {4, 5, 8, 12, 14}


@dataclass(frozen=True)
class ImageSize:
    width: int
    height: int


@dataclass(frozen=True)
class CalibrationManifest:
    calibration_version: str
    pixel_size_mm: float | None
    camera_matrix: list[list[float]] | None
    distortion_coefficients: list[float] | None
    weld_line: WeldLine
    image_size: ImageSize | None = None
    camera_id: str | None = None
    camera_model: str | None = None
    lens_model: str | None = None
    working_distance_mm: float | None = None
    operator: str | None = None
    created_at: str | None = None
    notes: str | None = None

    def to_calibration(self) -> Calibration:
        return Calibration(
            pixel_size_mm=self.pixel_size_mm,
            calibration_version=self.calibration_version,
            camera_matrix=self.camera_matrix,
            distortion_coefficients=self.distortion_coefficients,
        )


@dataclass(frozen=True)
class CalibrationValidationResult:
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    manifest: CalibrationManifest | None = None


def load_calibration_manifest(path: str | Path) -> CalibrationManifest:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return parse_calibration_manifest(data)


def parse_calibration_manifest(data: dict[str, Any]) -> CalibrationManifest:
    weld_data = data.get("weld_line") or {}
    image_size_data = data.get("image_size")
    image_size = None
    if isinstance(image_size_data, dict):
        image_size = ImageSize(
            width=int(image_size_data.get("width", 0)),
            height=int(image_size_data.get("height", 0)),
        )

    return CalibrationManifest(
        calibration_version=str(data.get("calibration_version", "")),
        pixel_size_mm=_optional_float(data.get("pixel_size_mm")),
        camera_matrix=_parse_camera_matrix(data.get("camera_matrix")),
        distortion_coefficients=_parse_distortion(data.get("distortion_coefficients")),
        weld_line=WeldLine(
            x1=float(weld_data.get("x1", 0)),
            y1=float(weld_data.get("y1", 0)),
            x2=float(weld_data.get("x2", 0)),
            y2=float(weld_data.get("y2", 0)),
            line_version=str(weld_data.get("line_version", "line-default-v0")),
        ),
        image_size=image_size,
        camera_id=_optional_string(data.get("camera_id")),
        camera_model=_optional_string(data.get("camera_model")),
        lens_model=_optional_string(data.get("lens_model")),
        working_distance_mm=_optional_float(data.get("working_distance_mm")),
        operator=_optional_string(data.get("operator")),
        created_at=_optional_string(data.get("created_at")),
        notes=_optional_string(data.get("notes")),
    )


def validate_calibration_manifest(path: str | Path) -> CalibrationValidationResult:
    manifest_path = Path(path)
    if not manifest_path.exists():
        return CalibrationValidationResult(False, (f"calibration file not found: {manifest_path}",), ())

    try:
        manifest = load_calibration_manifest(manifest_path)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return CalibrationValidationResult(False, (f"cannot parse calibration: {exc}",), ())

    errors: list[str] = []
    warnings: list[str] = []

    if not manifest.calibration_version:
        errors.append("calibration_version is required")
    if manifest.pixel_size_mm is None:
        warnings.append("pixel_size_mm is not set; metric output will be disabled")
    elif manifest.pixel_size_mm <= 0:
        errors.append("pixel_size_mm must be positive")

    if manifest.camera_matrix is None:
        warnings.append("camera_matrix is not set; undistort will be bypassed")
    elif not _is_valid_camera_matrix(manifest.camera_matrix):
        errors.append("camera_matrix must be a 3x3 numeric matrix")

    if manifest.distortion_coefficients is None:
        warnings.append("distortion_coefficients is not set; undistort will be bypassed")
    elif len(manifest.distortion_coefficients) not in VALID_DISTORTION_LENGTHS:
        errors.append(f"distortion_coefficients length must be one of {sorted(VALID_DISTORTION_LENGTHS)}")

    if (manifest.camera_matrix is None) != (manifest.distortion_coefficients is None):
        warnings.append("camera_matrix and distortion_coefficients should be supplied together")

    if manifest.image_size is None:
        warnings.append("image_size is not set; weld line bounds cannot be checked")
    elif manifest.image_size.width <= 0 or manifest.image_size.height <= 0:
        errors.append("image_size.width and image_size.height must be positive")

    if manifest.weld_line.x1 == manifest.weld_line.x2 and manifest.weld_line.y1 == manifest.weld_line.y2:
        errors.append("weld_line points must not be identical")
    if manifest.image_size is not None and manifest.image_size.width > 0 and manifest.image_size.height > 0:
        for name, x, y in (
            ("weld_line.p1", manifest.weld_line.x1, manifest.weld_line.y1),
            ("weld_line.p2", manifest.weld_line.x2, manifest.weld_line.y2),
        ):
            if x < 0 or y < 0 or x >= manifest.image_size.width or y >= manifest.image_size.height:
                errors.append(f"{name} is outside image bounds")

    if not manifest.camera_id:
        warnings.append("camera_id is not set; calibration traceability is weaker")
    if not manifest.created_at:
        warnings.append("created_at is not set; calibration age cannot be audited")

    return CalibrationValidationResult(
        valid=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        manifest=manifest,
    )


def load_runtime_calibration(path: str | Path) -> tuple[Calibration, WeldLine, CalibrationValidationResult]:
    result = validate_calibration_manifest(path)
    if result.manifest is None:
        raise ValueError("; ".join(result.errors) or f"invalid calibration file: {path}")
    return result.manifest.to_calibration(), result.manifest.weld_line, result


def _parse_camera_matrix(value: Any) -> list[list[float]] | None:
    if value is None:
        return None
    return [[float(item) for item in row] for row in value]


def _parse_distortion(value: Any) -> list[float] | None:
    if value is None:
        return None
    return [float(item) for item in value]


def _is_valid_camera_matrix(value: list[list[float]]) -> bool:
    return len(value) == 3 and all(len(row) == 3 for row in value)


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None
