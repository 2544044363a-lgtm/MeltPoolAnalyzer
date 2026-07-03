"""Simple time-series filters for measurement stabilization."""

from __future__ import annotations

from collections import deque
from statistics import median


class MovingAverage:
    def __init__(self, window_size: int = 5) -> None:
        if window_size <= 0:
            raise ValueError("window_size must be positive")
        self._values: deque[float] = deque(maxlen=window_size)

    def update(self, value: float) -> float:
        self._values.append(float(value))
        return sum(self._values) / len(self._values)


class MedianFilter:
    def __init__(self, window_size: int = 5) -> None:
        if window_size <= 0:
            raise ValueError("window_size must be positive")
        self._values: deque[float] = deque(maxlen=window_size)

    def update(self, value: float) -> float:
        self._values.append(float(value))
        return float(median(self._values))

