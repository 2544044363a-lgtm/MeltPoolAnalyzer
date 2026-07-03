from __future__ import annotations

from src.utils.monitor import PerformanceMonitor


def test_monitor_snapshot_does_not_require_gpu():
    snapshot = PerformanceMonitor().snapshot()

    assert hasattr(snapshot, "cpu_percent")
    assert hasattr(snapshot, "gpu_percent")

