"""Diagnostic bundle generation."""

from __future__ import annotations

from pathlib import Path
import json
from zipfile import ZIP_DEFLATED, ZipFile

from src.camera.config import validate_camera_config


def create_diagnostic_bundle(
    output_path: str | Path = "output/exports/diagnostic_bundle.zip",
    include_dirs: tuple[str, ...] = ("config", "output/logs"),
) -> Path:
    bundle_path = Path(output_path)
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(bundle_path, "w", ZIP_DEFLATED) as zf:
        for directory in include_dirs:
            root = Path(directory)
            if not root.exists():
                continue
            for file_path in root.rglob("*"):
                if file_path.is_file():
                    zf.write(file_path, file_path.as_posix())
        zf.writestr("diagnostics/camera_config_validation.json", _camera_config_report())
    return bundle_path


def _camera_config_report(config_path: str | Path = "config/camera_config.json") -> str:
    result = validate_camera_config(config_path)
    payload = {
        "valid": result.valid,
        "errors": list(result.errors),
        "warnings": list(result.warnings),
        "config": None,
    }
    if result.config is not None:
        payload["config"] = {
            "camera_id": result.config.camera_id,
            "driver": result.config.driver,
            "source": result.config.source,
            "exposure_us": result.config.exposure_us,
            "gain": result.config.gain,
            "fps": result.config.fps,
            "width": result.config.width,
            "height": result.config.height,
            "trigger_mode": result.config.trigger_mode,
            "reconnect_attempts": result.config.reconnect_attempts,
            "reconnect_interval_ms": result.config.reconnect_interval_ms,
            "frame_timeout_ms": result.config.frame_timeout_ms,
        }
    return json.dumps(payload, ensure_ascii=False, indent=2)
