from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from src.inference.backends import OnnxRuntimeSegmentor
from src.inference.model_loader import load_segmentor
from src.inference.segmentor import ThresholdSegmentor


class FakeOnnxSession:
    def __init__(self, model_path: str, providers: list[str]) -> None:
        self.model_path = model_path
        self.providers = providers

    def get_inputs(self):
        return [SimpleNamespace(name="images")]

    def run(self, _output_names, _feeds):
        scores = np.zeros((1, 1, 5, 6), dtype=np.float32)
        scores[:, :, 1:4, 2:5] = 0.9
        return [scores]


def test_onnx_runtime_segmentor_parses_mask_output(monkeypatch, tmp_path):
    monkeypatch.setitem(
        sys.modules,
        "onnxruntime",
        SimpleNamespace(InferenceSession=FakeOnnxSession),
    )
    model_path = tmp_path / "model.onnx"
    model_path.write_bytes(b"fake")
    segmentor = OnnxRuntimeSegmentor(
        model_path=model_path,
        model_version="onnx-test-v1",
        input_width=6,
        input_height=5,
        confidence_threshold=0.5,
    )

    result = segmentor.predict(np.zeros((10, 12, 3), dtype=np.uint8))

    assert result.model_version == "onnx-test-v1"
    assert result.mask.shape == (10, 12)
    assert result.confidence == pytest.approx(0.9)
    assert result.mask.max() == 255


def test_model_loader_selects_onnx_backend_when_available(monkeypatch, tmp_path):
    monkeypatch.setitem(
        sys.modules,
        "onnxruntime",
        SimpleNamespace(InferenceSession=FakeOnnxSession),
    )
    model_path = tmp_path / "model.onnx"
    model_path.write_bytes(b"fake")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "model_id": "meltpool-onnx-test",
                "model_version": "onnx-v1",
                "backend": "onnx",
                "task": "segmentation",
                "input_size": {"width": 6, "height": 5},
                "classes": ["melt_pool"],
                "files": [{"path": model_path.name}],
            }
        ),
        encoding="utf-8",
    )

    segmentor = load_segmentor(manifest_path=str(manifest_path))

    assert isinstance(segmentor, OnnxRuntimeSegmentor)
    assert segmentor.model_version == "onnx-v1"


def test_model_loader_falls_back_when_backend_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "onnxruntime", None)
    model_path = tmp_path / "model.onnx"
    model_path.write_bytes(b"fake")

    segmentor = load_segmentor(
        model_path=str(model_path),
        model_version="onnx-missing-runtime",
        backend="onnx",
        input_size=(32, 32),
    )

    assert isinstance(segmentor, ThresholdSegmentor)
    assert segmentor.model_version == "onnx-missing-runtime"
