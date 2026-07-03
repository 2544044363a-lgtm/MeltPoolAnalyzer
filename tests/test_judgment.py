from __future__ import annotations

from src.judgment.rule_engine import RangeThreshold, RecipeThresholds, RuleEngine
from src.types import DeviationResult, PoolGeometry, Status


def test_rule_engine_good_without_violations():
    engine = RuleEngine()
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)

    result = engine.evaluate(geometry, deviation=None, confidence=0.9)

    assert result.status == Status.GOOD


def test_rule_engine_warns_on_single_violation():
    engine = RuleEngine(RecipeThresholds(width_mm=RangeThreshold(maximum=0.05)))
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)

    result = engine.evaluate(geometry, deviation=None, confidence=0.9)

    assert result.status == Status.WARNING
    assert "WIDTH_HIGH" in result.codes


def test_rule_engine_warns_on_multi_violation_before_consecutive_limit():
    engine = RuleEngine(
        RecipeThresholds(
            width_mm=RangeThreshold(maximum=0.05),
            area_mm2=RangeThreshold(maximum=0.01),
            consecutive_process_ng_frames=3,
        )
    )
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)

    result = engine.evaluate(geometry, deviation=None, confidence=0.9)

    assert result.status == Status.WARNING
    assert "WIDTH_HIGH" in result.codes
    assert "AREA_HIGH" in result.codes
    assert "PROCESS_NG" not in result.codes


def test_rule_engine_ng_on_persistent_process_violation():
    engine = RuleEngine(
        RecipeThresholds(
            width_mm=RangeThreshold(maximum=0.05),
            consecutive_process_ng_frames=3,
        )
    )
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)

    results = [engine.evaluate(geometry, deviation=None, confidence=0.9) for _ in range(3)]

    assert results[0].status == Status.WARNING
    assert results[1].status == Status.WARNING
    assert results[2].status == Status.NG
    assert "PROCESS_NG" in results[2].codes


def test_rule_engine_uses_signed_deviation_for_quality_threshold():
    engine = RuleEngine(RecipeThresholds(deviation_mm=RangeThreshold(maximum=0.5)))
    geometry = PoolGeometry(10, 20, 200, 60, 5, 5, 0.5, 2, 0, width_mm=0.1, height_mm=0.2, area_mm2=0.02)
    deviation = DeviationResult(
        deviation_px=1.0,
        signed_deviation_px=-10.0,
        deviation_mm=0.1,
        signed_deviation_mm=-1.0,
        direction="RIGHT_OR_DOWN",
        line_coefficients=(0.0, -1.0, 0.0),
        weld_center=(99.0, 99.0),
        pool_center=(5.0, 5.0),
    )

    result = engine.evaluate(geometry, deviation=deviation, confidence=0.9)

    assert result.status == Status.WARNING
    assert "DEVIATION_HIGH" in result.codes
