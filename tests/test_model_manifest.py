from __future__ import annotations

import json

from src.inference.model_loader import load_segmentor
from src.inference.model_manifest import sha256_file, validate_model_manifest


def test_model_manifest_validates_file_hash_and_metadata(tmp_path):
    model_file = tmp_path / "meltpool_test.onnx"
    model_file.write_bytes(b"fake onnx model for manifest validation")
    manifest = {
        "model_id": "meltpool-seg-test",
        "model_version": "meltpool-seg-v1.2.3",
        "backend": "onnx",
        "task": "segmentation",
        "input_size": {"width": 640, "height": 640},
        "classes": ["melt_pool"],
        "files": [
            {
                "path": model_file.name,
                "sha256": sha256_file(model_file),
                "size_bytes": model_file.stat().st_size,
            }
        ],
        "metrics": {"mask_iou": 0.91},
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = validate_model_manifest(manifest_path, require_files=True)

    assert result.valid is True
    assert result.errors == ()
    assert result.manifest is not None
    assert result.manifest.model_version == "meltpool-seg-v1.2.3"


def test_model_manifest_reports_missing_required_fields(tmp_path):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps({"backend": "unknown"}), encoding="utf-8")

    result = validate_model_manifest(manifest_path)

    assert result.valid is False
    assert "model_id is required" in result.errors
    assert any("backend must be one of" in error for error in result.errors)


def test_model_loader_uses_manifest_version_without_real_backend(tmp_path):
    manifest = {
        "model_id": "meltpool-seg-test",
        "model_version": "meltpool-seg-v9.9.9",
        "backend": "threshold",
        "task": "segmentation",
        "input_size": {"width": 320, "height": 320},
        "classes": ["melt_pool"],
        "files": [],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    segmentor = load_segmentor(manifest_path=str(manifest_path))

    assert segmentor.model_version == "meltpool-seg-v9.9.9"
