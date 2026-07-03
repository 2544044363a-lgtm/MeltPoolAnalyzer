"""Model loading facade."""

from __future__ import annotations

from pathlib import Path

from src.inference.backends import (
    InferenceBackendUnavailable,
    OnnxRuntimeSegmentor,
    TensorRTSegmentor,
    UltralyticsYoloSegmentor,
)
from src.inference.model_manifest import load_model_manifest, validate_model_manifest
from src.inference.segmentor import ThresholdSegmentor


def load_segmentor(
    model_path: str | None = None,
    manifest_path: str | None = None,
    model_version: str | None = None,
    backend: str | None = None,
    input_size: int | tuple[int, int] | None = None,
    confidence_threshold: float = 0.5,
    iou_threshold: float = 0.45,
    device: str | None = None,
):
    """Load a segmentor.

    Real backends are optional. Missing dependencies or model files fall back
    to the threshold segmentor so development and diagnostics still run.
    """

    resolved_version = model_version
    resolved_backend = backend
    input_width, input_height = _parse_input_size(input_size)
    if manifest_path:
        result = validate_model_manifest(manifest_path, require_files=False)
        if result.valid and result.manifest is not None:
            manifest = result.manifest
            resolved_version = manifest.model_version
            resolved_backend = manifest.backend
            input_width = manifest.input_width or input_width
            input_height = manifest.input_height or input_height
            if manifest.primary_file and model_path is None:
                model_path = str(Path(manifest_path).parent / manifest.primary_file.path)
        elif Path(manifest_path).exists():
            manifest = load_model_manifest(manifest_path)
            resolved_version = resolved_version or manifest.model_version
            resolved_backend = resolved_backend or manifest.backend

    resolved_version = resolved_version or "threshold-v0"
    resolved_backend = (resolved_backend or "threshold").lower()

    if model_path and Path(model_path).exists():
        try:
            if resolved_backend == "onnx":
                return OnnxRuntimeSegmentor(
                    model_path=model_path,
                    model_version=resolved_version,
                    input_width=input_width,
                    input_height=input_height,
                    confidence_threshold=confidence_threshold,
                )
            if resolved_backend == "yolo":
                return UltralyticsYoloSegmentor(
                    model_path=model_path,
                    model_version=resolved_version,
                    input_size=max(input_width, input_height),
                    confidence_threshold=confidence_threshold,
                    iou_threshold=iou_threshold,
                    device=device,
                )
            if resolved_backend == "tensorrt":
                return TensorRTSegmentor(model_path=model_path, model_version=resolved_version)
        except InferenceBackendUnavailable:
            pass

    return ThresholdSegmentor(model_version=resolved_version or "threshold-v0")


def _parse_input_size(value: int | tuple[int, int] | None) -> tuple[int, int]:
    if value is None:
        return 640, 640
    if isinstance(value, int):
        return value, value
    return int(value[0]), int(value[1])
