"""Region of interest helpers."""

from __future__ import annotations

import numpy as np


def crop_roi(image: np.ndarray, roi: tuple[int, int, int, int] | None) -> np.ndarray:
    if roi is None:
        return image
    x, y, w, h = roi
    if w <= 0 or h <= 0:
        raise ValueError("ROI width and height must be positive")
    return image[y : y + h, x : x + w]

