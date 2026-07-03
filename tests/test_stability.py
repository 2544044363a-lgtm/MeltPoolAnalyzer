from __future__ import annotations

from src.analysis.stability import StabilityAnalyzer, StabilityThresholds
from src.types import Status


def test_stability_good_for_low_variation():
    analyzer = StabilityAnalyzer(window_size=5)
    result = None
    for value in [10.0, 10.1, 9.9, 10.0, 10.05]:
        result = analyzer.update({"width": value, "height": 20.0, "area": 100.0, "offset": 0.2})

    assert result is not None
    assert result.status == Status.GOOD


def test_stability_warns_on_offset_std():
    analyzer = StabilityAnalyzer(
        window_size=5,
        thresholds=StabilityThresholds(offset_std_warning=1.0, offset_std_unstable=5.0),
    )
    result = None
    for offset in [0, 0, 0, 3, 3]:
        result = analyzer.update({"width": 10.0, "height": 20.0, "area": 100.0, "offset": offset})

    assert result is not None
    assert result.status == Status.WARNING

