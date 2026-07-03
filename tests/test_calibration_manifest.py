from __future__ import annotations

import json

from src.preprocessing.calibration_manifest import load_runtime_calibration, validate_calibration_manifest


def _base_manifest() -> dict[str, object]:
    return {
        "calibration_version": "calib-test-v1",
        "camera_id": "camera-01",
        "camera_model": "test-camera",
        "lens_model": "test-lens",
        "working_distance_mm": 120.0,
        "image_size": {"width": 640, "height": 480},
        "pixel_size_mm": 0.01,
        "camera_matrix": [
            [800.0, 0.0, 320.0],
            [0.0, 800.0, 240.0],
            [0.0, 0.0, 1.0],
        ],
        "distortion_coefficients": [0.0, 0.0, 0.0, 0.0, 0.0],
        "weld_line": {"x1": 10, "y1": 240, "x2": 630, "y2": 240, "line_version": "line-v1"},
        "operator": "tester",
        "created_at": "2026-06-18T00:00:00+08:00",
    }


def test_calibration_manifest_validates_complete_file(tmp_path):
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(_base_manifest()), encoding="utf-8")

    result = validate_calibration_manifest(path)

    assert result.valid is True
    assert result.errors == ()
    assert result.manifest is not None
    assert result.manifest.calibration_version == "calib-test-v1"
    assert result.manifest.to_calibration().is_metric_enabled is True


def test_calibration_manifest_allows_pixel_only_mode_with_warnings(tmp_path):
    data = _base_manifest()
    data["pixel_size_mm"] = None
    data["camera_matrix"] = None
    data["distortion_coefficients"] = None
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    result = validate_calibration_manifest(path)

    assert result.valid is True
    assert "pixel_size_mm is not set; metric output will be disabled" in result.warnings
    assert result.manifest is not None
    assert result.manifest.to_calibration().is_metric_enabled is False


def test_calibration_manifest_rejects_invalid_scale_and_weld_line(tmp_path):
    data = _base_manifest()
    data["pixel_size_mm"] = -0.01
    data["weld_line"] = {"x1": 100, "y1": 100, "x2": 100, "y2": 100, "line_version": "line-bad"}
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    result = validate_calibration_manifest(path)

    assert result.valid is False
    assert "pixel_size_mm must be positive" in result.errors
    assert "weld_line points must not be identical" in result.errors


def test_load_runtime_calibration_returns_typed_objects(tmp_path):
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(_base_manifest()), encoding="utf-8")

    calibration, weld_line, result = load_runtime_calibration(path)

    assert result.valid is True
    assert calibration.calibration_version == "calib-test-v1"
    assert weld_line.line_version == "line-v1"
