"""Denoising helpers."""

from __future__ import annotations

import numpy as np


def gaussian_blur(image: np.ndarray, kernel_size: int = 5) -> np.ndarray:
    try:
        import cv2
    except ImportError:
        return image
    if kernel_size % 2 == 0:
        kernel_size += 1
    return cv2.GaussianBlur(image, (kernel_size, kernel_size), 0)

