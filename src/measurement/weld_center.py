"""Display-only weld-center projection helper."""

from __future__ import annotations

from collections import deque

from src.measurement.deviation import project_point_to_line
from src.types import PoolGeometry, WeldLine


class WeldCenterDisplayTracker:
    """Track recent pool centers for display-only weld-center prediction."""

    def __init__(self, window_size: int = 10) -> None:
        if window_size <= 0:
            raise ValueError("window_size must be positive")
        self._centers: deque[tuple[float, float]] = deque(maxlen=window_size)

    def reset(self) -> None:
        self._centers.clear()

    def update(
        self,
        geometry: PoolGeometry | None,
        weld_line: WeldLine,
    ) -> tuple[tuple[float, float] | None, tuple[float, float] | None, str]:
        """Return ``(weld_center, predicted_center, status)`` for UI/overlay.

        The returned weld center is not a quality-control input. Prediction uses
        the last two valid pool centers when available; otherwise the current
        center is projected directly to the calibrated weld line.
        """

        if geometry is None or geometry.area_px <= 0:
            return None, None, "invalid"

        current = (float(geometry.center_x), float(geometry.center_y))
        predicted = current
        status = "calibrated"
        if len(self._centers) >= 2:
            previous = self._centers[-2]
            latest = self._centers[-1]
            predicted = (
                latest[0] + (latest[0] - previous[0]),
                latest[1] + (latest[1] - previous[1]),
            )
            status = "predicting"

        try:
            weld_center = project_point_to_line(predicted[0], predicted[1], weld_line)
        except ValueError:
            return None, predicted, "invalid"

        self._centers.append(current)
        return weld_center, predicted, status
