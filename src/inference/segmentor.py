"""Segmentation interfaces and a classical fallback segmentor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class SegmentationResult:
    mask: np.ndarray
    confidence: float
    inference_ms: float
    model_version: str
    instance_masks: tuple[np.ndarray, ...] | None = None
    instance_confidences: tuple[float, ...] | None = None


class Segmentor(Protocol):
    model_version: str

    def predict(self, frame: np.ndarray) -> SegmentationResult:
        raise NotImplementedError


class ThresholdSegmentor:
    """Simple bright-region segmentor for offline smoke tests without a model."""

    def __init__(self, threshold: int = 180, model_version: str = "threshold-v0") -> None:
        self.threshold = threshold
        self.model_version = model_version

    def predict(self, frame: np.ndarray) -> SegmentationResult:
        import time

        start = time.perf_counter()
        if frame.ndim == 3:
            gray = frame.mean(axis=2)
        else:
            gray = frame
        mask = (gray >= self.threshold).astype(np.uint8) * 255
        elapsed = (time.perf_counter() - start) * 1000.0
        confidence = 1.0 if np.any(mask > 0) else 0.0
        return SegmentationResult(mask=mask, confidence=confidence, inference_ms=elapsed, model_version=self.model_version)
