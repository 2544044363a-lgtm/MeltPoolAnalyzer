from __future__ import annotations

import numpy as np
import pytest

from src.types import Calibration


@pytest.fixture
def metric_calibration() -> Calibration:
    return Calibration(pixel_size_mm=0.01, calibration_version="test-calib-v1")


@pytest.fixture
def rectangle_mask() -> np.ndarray:
    mask = np.zeros((100, 120), dtype=np.uint8)
    mask[30:50, 40:80] = 255
    return mask

