"""Single-frame and consecutive anomaly detection."""

from __future__ import annotations

from dataclasses import dataclass

from src.types import PoolGeometry, Status


@dataclass(frozen=True)
class AnomalyThresholds:
    area_jump_ratio: float = 0.30
    width_jump_ratio: float = 0.20
    height_jump_ratio: float = 0.20
    center_jump_px: float = 15.0
    min_area_px: float = 5.0
    max_consecutive_warning: int = 3


class AnomalyDetector:
    def __init__(self, thresholds: AnomalyThresholds | None = None) -> None:
        self.thresholds = thresholds or AnomalyThresholds()
        self._previous: PoolGeometry | None = None
        self._consecutive = 0

    def update(self, current: PoolGeometry | None) -> tuple[Status, list[str], bool]:
        codes: list[str] = []

        if current is None:
            codes.append("MASK_MISSING")
            return self._finalize(codes, valid_flag=False)

        if current.area_px < self.thresholds.min_area_px:
            codes.append("MASK_TOO_SMALL")

        if self._previous is not None:
            prev = self._previous
            codes.extend(_ratio_jump("AREA_JUMP", prev.area_px, current.area_px, self.thresholds.area_jump_ratio))
            codes.extend(_ratio_jump("WIDTH_JUMP", prev.width_px, current.width_px, self.thresholds.width_jump_ratio))
            codes.extend(_ratio_jump("HEIGHT_JUMP", prev.height_px, current.height_px, self.thresholds.height_jump_ratio))
            center_delta = ((prev.center_x - current.center_x) ** 2 + (prev.center_y - current.center_y) ** 2) ** 0.5
            if center_delta >= self.thresholds.center_jump_px:
                codes.append("CENTER_JUMP")

        self._previous = current
        return self._finalize(codes, valid_flag=not codes)

    def _finalize(self, codes: list[str], valid_flag: bool) -> tuple[Status, list[str], bool]:
        if codes:
            self._consecutive += 1
            status = Status.NG if self._consecutive >= self.thresholds.max_consecutive_warning else Status.WARNING
            return status, codes, valid_flag
        self._consecutive = 0
        return Status.GOOD, [], True


def _ratio_jump(code: str, previous: float, current: float, threshold: float) -> list[str]:
    if abs(previous) < 1e-9:
        return []
    if abs(current - previous) / abs(previous) >= threshold:
        return [code]
    return []

