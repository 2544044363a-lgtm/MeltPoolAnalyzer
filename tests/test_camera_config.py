from __future__ import annotations

import json
from zipfile import ZipFile

from src.camera.config import validate_camera_config
from src.camera.health import CameraConnectionState, evaluate_camera_health
from src.utils.diagnostics import create_diagnostic_bundle


def _camera_config() -> dict[str, object]:
    return {
        "camera_id": "cam-test",
        "driver": "opencv",
        "source": 0,
        "exposure_us": 5000,
        "gain": 0,
        "fps": 30,
        "width": 1280,
        "height": 720,
        "trigger_mode": "off",
        "reconnect_attempts": 3,
        "reconnect_interval_ms": 1000,
        "frame_timeout_ms": 1000,
    }


def test_camera_config_validates_normal_opencv_config(tmp_path):
    path = tmp_path / "camera_config.json"
    path.write_text(json.dumps(_camera_config()), encoding="utf-8")

    result = validate_camera_config(path)

    assert result.valid is True
    assert result.errors == ()
    assert result.config is not None
    assert result.config.camera_id == "cam-test"


def test_camera_config_rejects_invalid_values(tmp_path):
    data = _camera_config()
    data.update(
        {
            "camera_id": "",
            "driver": "unknown",
            "exposure_us": 0,
            "gain": -1,
            "fps": 0,
            "width": 0,
            "height": -1,
            "trigger_mode": "bad",
        }
    )
    path = tmp_path / "camera_config.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    result = validate_camera_config(path)

    assert result.valid is False
    assert "camera_id is required" in result.errors
    assert "exposure_us must be positive" in result.errors
    assert any("driver must be one of" in error for error in result.errors)


def test_camera_config_warns_for_industrial_sdk_driver(tmp_path):
    data = _camera_config()
    data["driver"] = "hikvision_mvs"
    data["source"] = "SN123456"
    path = tmp_path / "camera_config.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    result = validate_camera_config(path)

    assert result.valid is True
    assert "industrial SDK driver is configured; runtime requires vendor SDK installation" in result.warnings


def test_camera_health_detects_degraded_and_fault_states():
    degraded = evaluate_camera_health(
        camera_id="cam-test",
        expected_fps=30,
        measured_fps=15,
        received_frames=100,
        dropped_frames=1,
        empty_frames=0,
    )
    fault = evaluate_camera_health(
        camera_id="cam-test",
        expected_fps=30,
        measured_fps=None,
        received_frames=0,
        consecutive_failures=3,
        last_error="timeout",
    )

    assert degraded.state == CameraConnectionState.DEGRADED
    assert degraded.fps_ratio == 0.5
    assert fault.state == CameraConnectionState.FAULT


def test_diagnostic_bundle_contains_camera_config_report(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    camera_config = config_dir / "camera_config.json"
    camera_config.write_text(json.dumps(_camera_config()), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    bundle = create_diagnostic_bundle(output_path=tmp_path / "diagnostics.zip", include_dirs=("config",))

    with ZipFile(bundle) as zf:
        assert "diagnostics/camera_config_validation.json" in zf.namelist()
        report = json.loads(zf.read("diagnostics/camera_config_validation.json").decode("utf-8"))

    assert report["valid"] is True
    assert report["config"]["camera_id"] == "cam-test"
