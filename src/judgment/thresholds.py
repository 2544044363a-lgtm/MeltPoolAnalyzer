"""Threshold loading helpers."""

from __future__ import annotations

import json
from pathlib import Path

from src.analysis.anomaly import AnomalyThresholds
from src.analysis.stability import StabilityThresholds
from src.judgment.rule_engine import RangeThreshold, RecipeThresholds


def load_recipe_thresholds(path: str | Path) -> RecipeThresholds:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    judgment = data.get("judgment", {})
    anomaly = data.get("anomaly", {})
    # Support both _mm and _px key naming conventions
    return RecipeThresholds(
        width_mm=_range(judgment.get("width_mm") or judgment.get("width_px", {})),
        height_mm=_range(judgment.get("height_mm") or judgment.get("height_px", {})),
        area_mm2=_range(judgment.get("area_mm2") or judgment.get("area_px", {})),
        deviation_mm=_range(judgment.get("deviation_mm") or judgment.get("deviation_px", {"maximum": 0.10})),
        min_confidence=float(judgment.get("min_confidence", 0.50)),
        consecutive_process_ng_frames=int(anomaly.get("consecutive_ng_frames", 5)),
    )


def load_stability_thresholds(path: str | Path) -> tuple[StabilityThresholds, int]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    stability = data.get("stability") or {}
    anomaly = data.get("anomaly") or {}
    return (
        StabilityThresholds(
            cv_warning=float(stability.get("cv_warning", 0.15)),
            cv_unstable=float(stability.get("cv_unstable", 0.35)),
            offset_std_warning=float(stability.get("offset_std_warning", 15.0)),
            offset_std_unstable=float(stability.get("offset_std_unstable", 60.0)),
        ),
        int(stability.get("window_size", anomaly.get("window_size", 30))),
    )


def load_anomaly_thresholds(path: str | Path) -> AnomalyThresholds:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    anomaly = data.get("anomaly") or {}
    area_mutation_factor = float(anomaly.get("area_mutation_factor", 1.5))
    return AnomalyThresholds(
        area_jump_ratio=float(anomaly.get("area_jump_ratio", max(area_mutation_factor - 1.0, 0.0))),
        width_jump_ratio=float(anomaly.get("width_jump_ratio", 0.35)),
        height_jump_ratio=float(anomaly.get("height_jump_ratio", 0.35)),
        center_jump_px=float(anomaly.get("center_jump_threshold_px", 30.0)),
        min_area_px=float(anomaly.get("min_area_px", 20.0)),
        max_consecutive_warning=int(anomaly.get("consecutive_ng_frames", 5)),
    )


def _range(data: dict[str, float | None]) -> RangeThreshold:
    return RangeThreshold(
        minimum=data.get("minimum"),
        maximum=data.get("maximum"),
        warning_margin_ratio=float(data.get("warning_margin_ratio", 0.10)),
    )
