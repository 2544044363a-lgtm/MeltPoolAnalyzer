"""Runtime performance monitor."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PerformanceSnapshot:
    cpu_percent: float | None
    memory_percent: float | None
    disk_free_gb: float | None
    gpu_percent: float | None
    gpu_memory_percent: float | None


class PerformanceMonitor:
    def __init__(self, disk_path: str | Path = ".") -> None:
        self.disk_path = Path(disk_path)
        try:
            import psutil  # type: ignore
        except ImportError:
            psutil = None
        self._psutil = psutil

        self._nvml = None
        self._gpu_handle = None
        try:
            import pynvml  # type: ignore

            pynvml.nvmlInit()
            if pynvml.nvmlDeviceGetCount() > 0:
                self._gpu_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                self._nvml = pynvml
        except Exception:
            self._nvml = None
            self._gpu_handle = None

    def snapshot(self) -> PerformanceSnapshot:
        cpu = memory = disk_free = None
        if self._psutil is not None:
            cpu = float(self._psutil.cpu_percent(interval=None))
            memory = float(self._psutil.virtual_memory().percent)
            disk = self._psutil.disk_usage(str(self.disk_path.resolve()))
            disk_free = float(disk.free / (1024**3))

        gpu = gpu_mem = None
        if self._nvml is not None and self._gpu_handle is not None:
            util = self._nvml.nvmlDeviceGetUtilizationRates(self._gpu_handle)
            mem = self._nvml.nvmlDeviceGetMemoryInfo(self._gpu_handle)
            gpu = float(util.gpu)
            gpu_mem = float(mem.used / mem.total * 100.0) if mem.total else None

        return PerformanceSnapshot(
            cpu_percent=cpu,
            memory_percent=memory,
            disk_free_gb=disk_free,
            gpu_percent=gpu,
            gpu_memory_percent=gpu_mem,
        )

