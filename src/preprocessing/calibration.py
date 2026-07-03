"""Image calibration and metric conversion helpers."""

from __future__ import annotations

import numpy as np

from src.types import Calibration


def undistort(image: np.ndarray, calibration: Calibration) -> np.ndarray:
    if not calibration.camera_matrix or not calibration.distortion_coefficients:
        return image
    try:
        import cv2
    except ImportError:
        return image
    camera_matrix = np.array(calibration.camera_matrix, dtype=np.float64)
    coeffs = np.array(calibration.distortion_coefficients, dtype=np.float64)
    return cv2.undistort(image, camera_matrix, coeffs)

