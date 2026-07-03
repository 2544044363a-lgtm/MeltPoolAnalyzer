"""Sliding-window melt pool stability analysis."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from src.types import StabilityMetric, StabilityResult, Status


@dataclass(frozen=True)
class StabilityThresholds:
    cv_warning: float = 0.05
    cv_unstable: float = 0.10
    offset_std_warning: float = 2.0
    offset_std_unstable: float = 5.0


class StabilityAnalyzer:
    """Analyze Width/Height/Area/Offset stability over a sliding window."""

    def __init__(
        self,
        window_size: int = 30,
        thresholds: StabilityThresholds | None = None,
    ) -> None:
        if window_size <= 1:
            raise ValueError("window_size must be greater than 1")
        self.window_size = window_size
        self.thresholds = thresholds or StabilityThresholds()
        self._samples: deque[dict[str, float]] = deque(maxlen=window_size)

    def update(self, sample: dict[str, float]) -> StabilityResult:
        self._samples.append({key: float(value) for key, value in sample.items()})
        return self.evaluate()

    def evaluate(self) -> StabilityResult:
        if not self._samples:
            return StabilityResult(status=Status.WARNING, window_size=0, metrics={}, reasons=["NO_SAMPLES"])

        keys = sorted({key for sample in self._samples for key in sample})
        metrics: dict[str, StabilityMetric] = {}
        reasons: list[str] = []
        status = Status.GOOD

        for key in keys:
            values = np.array([sample[key] for sample in self._samples if key in sample], dtype=float)
            mean = float(values.mean())
            std = float(values.std(ddof=0))
            value_range = float(values.max() - values.min())
            cv = None if abs(mean) < 1e-9 else float(std / abs(mean))
            metrics[key] = StabilityMetric(mean=mean, std=std, cv=cv, value_range=value_range)

            if key.lower() == "offset":
                if std >= self.thresholds.offset_std_unstable:
                    status = Status.NG
                    reasons.append("OFFSET_STD_UNSTABLE")
                elif std >= self.thresholds.offset_std_warning and status != Status.NG:
                    status = Status.WARNING
                    reasons.append("OFFSET_STD_WARNING")
                continue

            if cv is None:
                continue
            if cv >= self.thresholds.cv_unstable:
                status = Status.NG
                reasons.append(f"{key.upper()}_CV_UNSTABLE")
            elif cv >= self.thresholds.cv_warning and status != Status.NG:
                status = Status.WARNING
                reasons.append(f"{key.upper()}_CV_WARNING")

        return StabilityResult(
            status=status,
            window_size=len(self._samples),
            metrics=metrics,
            reasons=reasons,
        )

