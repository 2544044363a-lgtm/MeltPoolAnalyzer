"""Rule-based GOOD/WARNING/NG judgment engine."""

from __future__ import annotations

from dataclasses import dataclass

from src.types import DeviationResult, JudgmentResult, PoolGeometry, Status


@dataclass(frozen=True)
class RangeThreshold:
    minimum: float | None = None
    maximum: float | None = None
    warning_margin_ratio: float = 0.10

    def evaluate(self, value: float, code: str) -> list[str]:
        codes: list[str] = []
        if self.minimum is not None and value < self.minimum:
            codes.append(f"{code}_LOW")
        if self.maximum is not None and value > self.maximum:
            codes.append(f"{code}_HIGH")
        return codes


@dataclass(frozen=True)
class RecipeThresholds:
    width_mm: RangeThreshold = RangeThreshold()
    height_mm: RangeThreshold = RangeThreshold()
    area_mm2: RangeThreshold = RangeThreshold()
    deviation_mm: RangeThreshold = RangeThreshold(maximum=0.10)
    min_confidence: float = 0.50
    consecutive_process_ng_frames: int = 5


class RuleEngine:
    def __init__(self, thresholds: RecipeThresholds | None = None) -> None:
        self.thresholds = thresholds or RecipeThresholds()
        self._consecutive_process_violations = 0

    def evaluate(
        self,
        geometry: PoolGeometry,
        deviation: DeviationResult | None,
        confidence: float,
        anomaly_codes: list[str] | None = None,
        stability_status: Status = Status.GOOD,
    ) -> JudgmentResult:
        codes: list[str] = list(anomaly_codes or [])

        if confidence < self.thresholds.min_confidence:
            codes.append("LOW_CONFIDENCE")

        if geometry.width_mm is not None:
            codes.extend(self.thresholds.width_mm.evaluate(geometry.width_mm, "WIDTH"))
        if geometry.height_mm is not None:
            codes.extend(self.thresholds.height_mm.evaluate(geometry.height_mm, "HEIGHT"))
        if geometry.area_mm2 is not None:
            codes.extend(self.thresholds.area_mm2.evaluate(geometry.area_mm2, "AREA"))
        if deviation is not None and deviation.signed_deviation_mm is not None:
            codes.extend(self.thresholds.deviation_mm.evaluate(abs(deviation.signed_deviation_mm), "DEVIATION"))

        if stability_status == Status.NG:
            codes.append("STABILITY_NG")
        elif stability_status == Status.WARNING:
            codes.append("STABILITY_WARNING")

        if not codes:
            self._consecutive_process_violations = 0
            return JudgmentResult(Status.GOOD, [], "All parameters within limits")

        process_codes = [code for code in codes if code.endswith("_HIGH") or code.endswith("_LOW")]
        if process_codes:
            self._consecutive_process_violations += 1
        else:
            self._consecutive_process_violations = 0

        ng_codes = {"ANOMALY_NG", "STABILITY_NG"}
        if self._consecutive_process_violations >= self.thresholds.consecutive_process_ng_frames:
            codes.append("PROCESS_NG")

        status = Status.NG if ng_codes.intersection(codes) or "PROCESS_NG" in codes else Status.WARNING
        return JudgmentResult(status, codes, ", ".join(codes))
