"""Camera configuration validation."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


SUPPORTED_DRIVERS = {"opencv", "hikvision_mvs", "basler_pylon", "video_file", "network_stream"}
SUPPORTED_TRIGGER_MODES = {"off", "software", "hardware"}


@dataclass(frozen=True)
class CameraConfig:
    camera_id: str
    driver: str
    source: str | int
    exposure_us: float
    gain: float
    fps: float
    width: int
    height: int
    trigger_mode: str
    reconnect_attempts: int = 3
    reconnect_interval_ms: int = 1000
    frame_timeout_ms: int = 1000


@dataclass(frozen=True)
class CameraConfigValidationResult:
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    config: CameraConfig | None = None


def load_camera_config(path: str | Path) -> CameraConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return parse_camera_config(data)


def parse_camera_config(data: dict[str, Any]) -> CameraConfig:
    return CameraConfig(
        camera_id=str(data.get("camera_id", "")),
        driver=str(data.get("driver", "")),
        source=_parse_source(data.get("source", 0)),
        exposure_us=float(data.get("exposure_us", 0)),
        gain=float(data.get("gain", 0)),
        fps=float(data.get("fps", 0)),
        width=int(data.get("width", 0)),
        height=int(data.get("height", 0)),
        trigger_mode=str(data.get("trigger_mode", "off")),
        reconnect_attempts=int(data.get("reconnect_attempts", 3)),
        reconnect_interval_ms=int(data.get("reconnect_interval_ms", 1000)),
        frame_timeout_ms=int(data.get("frame_timeout_ms", 1000)),
    )


def validate_camera_config(path: str | Path) -> CameraConfigValidationResult:
    config_path = Path(path)
    if not config_path.exists():
        return CameraConfigValidationResult(False, (f"camera config not found: {config_path}",), ())

    try:
        config = load_camera_config(config_path)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return CameraConfigValidationResult(False, (f"cannot parse camera config: {exc}",), ())

    errors: list[str] = []
    warnings: list[str] = []

    if not config.camera_id:
        errors.append("camera_id is required")
    if config.driver not in SUPPORTED_DRIVERS:
        errors.append(f"driver must be one of {sorted(SUPPORTED_DRIVERS)}")
    if config.exposure_us <= 0:
        errors.append("exposure_us must be positive")
    if config.exposure_us > 1_000_000:
        warnings.append("exposure_us is greater than 1 second; check camera units")
    if config.gain < 0:
        errors.append("gain must be non-negative")
    if config.fps <= 0:
        errors.append("fps must be positive")
    if config.fps > 500:
        warnings.append("fps is unusually high; verify camera capability")
    if config.width <= 0 or config.height <= 0:
        errors.append("width and height must be positive")
    if config.trigger_mode not in SUPPORTED_TRIGGER_MODES:
        errors.append(f"trigger_mode must be one of {sorted(SUPPORTED_TRIGGER_MODES)}")
    if config.reconnect_attempts < 0:
        errors.append("reconnect_attempts must be non-negative")
    if config.reconnect_interval_ms <= 0:
        errors.append("reconnect_interval_ms must be positive")
    if config.frame_timeout_ms <= 0:
        errors.append("frame_timeout_ms must be positive")

    if config.driver == "video_file":
        source_path = Path(str(config.source))
        if not source_path.exists():
            warnings.append(f"video_file source does not exist: {config.source}")
    if config.driver == "opencv" and isinstance(config.source, str) and not config.source:
        errors.append("opencv source must not be empty")
    if config.driver in {"hikvision_mvs", "basler_pylon"}:
        warnings.append("industrial SDK driver is configured; runtime requires vendor SDK installation")
    if config.trigger_mode != "off" and config.driver == "opencv":
        warnings.append("opencv driver may not support hardware/software trigger consistently")

    return CameraConfigValidationResult(
        valid=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        config=config,
    )


def _parse_source(value: Any) -> str | int:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return str(value)
