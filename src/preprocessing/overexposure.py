"""Overexposure checks."""

from __future__ import annotations

import numpy as np


def overexposed_ratio(image: np.ndarray, threshold: int = 250) -> float:
    if image.size == 0:
        return 0.0
    if image.ndim == 3:
        gray = image.max(axis=2)
    else:
        gray = image
    return float((gray >= threshold).sum() / gray.size)

