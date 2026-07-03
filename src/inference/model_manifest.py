"""Model manifest loading and validation.

The manifest is the handoff contract for industrial model releases. It lets
the project track exactly which model file, version, classes and metrics were
used without requiring the real inference backend during early development.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


SUPPORTED_BACKENDS = {"threshold", "yolo", "onnx", "tensorrt"}
SUPPORTED_FILE_EXTENSIONS = {".pt", ".onnx", ".engine", ".trt", ".pth"}


@dataclass(frozen=True)
class ModelFile:
    path: str
    sha256: str | None = None
    size_bytes: int | None = None


@dataclass(frozen=True)
class ModelManifest:
    model_id: str
    model_version: str
    backend: str
    task: str
    input_width: int
    input_height: int
    classes: tuple[str, ...]
    files: tuple[ModelFile, ...]
    dataset_version: str | None = None
    metrics: dict[str, float] | None = None
    notes: str | None = None

    @property
    def primary_file(self) -> ModelFile | None:
        return self.files[0] if self.files else None


@dataclass(frozen=True)
class ManifestValidationResult:
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    manifest: ModelManifest | None = None


def load_model_manifest(path: str | Path) -> ModelManifest:
    manifest_path = Path(path)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return parse_model_manifest(data)


def parse_model_manifest(data: dict[str, Any]) -> ModelManifest:
    input_size = data.get("input_size", {})
    files = tuple(
        ModelFile(
            path=str(item.get("path", "")),
            sha256=_optional_string(item.get("sha256")),
            size_bytes=_optional_int(item.get("size_bytes")),
        )
        for item in data.get("files", [])
        if isinstance(item, dict)
    )

    metrics = data.get("metrics")
    parsed_metrics = None
    if isinstance(metrics, dict):
        parsed_metrics = {str(key): float(value) for key, value in metrics.items()}

    return ModelManifest(
        model_id=str(data.get("model_id", "")),
        model_version=str(data.get("model_version", "")),
        backend=str(data.get("backend", "")),
        task=str(data.get("task", "")),
        input_width=int(input_size.get("width", 0)) if isinstance(input_size, dict) else 0,
        input_height=int(input_size.get("height", 0)) if isinstance(input_size, dict) else 0,
        classes=tuple(str(item) for item in data.get("classes", [])),
        files=files,
        dataset_version=_optional_string(data.get("dataset_version")),
        metrics=parsed_metrics,
        notes=_optional_string(data.get("notes")),
    )


def validate_model_manifest(
    path: str | Path,
    require_files: bool = False,
) -> ManifestValidationResult:
    manifest_path = Path(path)
    errors: list[str] = []
    warnings: list[str] = []

    if not manifest_path.exists():
        return ManifestValidationResult(False, (f"manifest not found: {manifest_path}",), ())

    try:
        manifest = load_model_manifest(manifest_path)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return ManifestValidationResult(False, (f"cannot parse manifest: {exc}",), ())

    if not manifest.model_id:
        errors.append("model_id is required")
    if not manifest.model_version:
        errors.append("model_version is required")
    if manifest.backend not in SUPPORTED_BACKENDS:
        errors.append(f"backend must be one of {sorted(SUPPORTED_BACKENDS)}")
    if manifest.task not in {"segmentation", "detection"}:
        errors.append("task must be segmentation or detection")
    if manifest.input_width <= 0 or manifest.input_height <= 0:
        errors.append("input_size.width and input_size.height must be positive")
    if not manifest.classes:
        errors.append("classes must contain at least one class name")
    if not manifest.files:
        if manifest.backend == "threshold":
            warnings.append("threshold backend does not require a model file")
        else:
            errors.append("files must contain at least one model file")

    base_dir = manifest_path.parent
    for item in manifest.files:
        file_path = (base_dir / item.path).resolve()
        suffix = file_path.suffix.lower()
        if suffix not in SUPPORTED_FILE_EXTENSIONS:
            errors.append(f"unsupported model file extension: {item.path}")
        if not file_path.exists():
            message = f"model file not found: {item.path}"
            if require_files:
                errors.append(message)
            else:
                warnings.append(message)
            continue
        if item.size_bytes is not None and file_path.stat().st_size != item.size_bytes:
            errors.append(f"size mismatch for {item.path}")
        if item.sha256:
            actual_sha = sha256_file(file_path)
            if actual_sha.lower() != item.sha256.lower():
                errors.append(f"sha256 mismatch for {item.path}")

    return ManifestValidationResult(
        valid=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        manifest=manifest,
    )


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
