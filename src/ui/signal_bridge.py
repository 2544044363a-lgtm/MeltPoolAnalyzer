"""Thread-safe signal bridge between worker threads and Qt main thread."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PyQt6.QtCore import QObject, pyqtSignal


@dataclass
class UiDisplayData:
    """Payload for a single frame's UI update."""

    overlay: np.ndarray | None
    width_px: float
    height_px: float
    area_px: float
    center_x: float
    center_y: float
    deviation_px: float | None
    confidence: float
    status: str
    message: str
    anomaly_codes: list[str]
    frame_number: int
    stage_timings: dict[str, float] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.stage_timings is None:
            self.stage_timings = {}


class UiSignalBridge(QObject):
    """Thread-safe signal bridge from workers to Qt main thread.

    Create this object in the main thread.  Emit signals from any
    worker thread — Qt automatically marshals them to the main thread
    via QueuedConnection.
    """

    display_result = pyqtSignal(object)  # UiDisplayData
    capture_error = pyqtSignal(str)
    camera_state_changed = pyqtSignal(str, object)  # state_name, extra_data
    storage_warning = pyqtSignal(str)
    stats_updated = pyqtSignal(object)  # dict with stage timings
    detection_finished = pyqtSignal()
