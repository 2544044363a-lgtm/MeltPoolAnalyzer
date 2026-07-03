"""Realtime threading primitives for industrial online detection.

The runtime favors bounded queues and dropping old frames over unbounded
backlogs. That keeps the live UI close to the latest camera state.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Condition, Event, Thread
import time
from typing import Generic, TypeVar


T = TypeVar("T")
R = TypeVar("R")


class QueueTimeout(TimeoutError):
    """Raised when a queue read times out."""


class QueueClosed(RuntimeError):
    """Raised when a closed queue has no more items."""


@dataclass(frozen=True)
class QueueStats:
    name: str
    max_size: int
    current_size: int
    pushed: int
    popped: int
    dropped_oldest: int
    closed: bool


class BoundedLatestQueue(Generic[T]):
    """Thread-safe bounded queue.

    By default the queue drops the oldest item when full, which keeps live
    display stages close to the newest frame.  Set ``drop_oldest=False`` for
    traceability-critical stages such as storage, where every processed record
    must be preserved.
    """

    def __init__(self, name: str, max_size: int, drop_oldest: bool = True) -> None:
        if max_size <= 0:
            raise ValueError("max_size must be positive")
        self.name = name
        self.max_size = max_size
        self.drop_oldest = drop_oldest
        self._items: deque[T] = deque()
        self._condition = Condition()
        self._pushed = 0
        self._popped = 0
        self._dropped_oldest = 0
        self._closed = False

    def put(self, item: T) -> None:
        with self._condition:
            if self._closed:
                raise QueueClosed(f"queue is closed: {self.name}")
            if len(self._items) >= self.max_size:
                if self.drop_oldest:
                    self._items.popleft()
                    self._dropped_oldest += 1
                else:
                    while len(self._items) >= self.max_size:
                        self._condition.wait()
                        if self._closed:
                            raise QueueClosed(f"queue is closed: {self.name}")
            self._items.append(item)
            self._pushed += 1
            self._condition.notify()

    def get(self, timeout: float | None = None) -> T:
        end_time = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while not self._items:
                if self._closed:
                    raise QueueClosed(f"queue is closed: {self.name}")
                if timeout is None:
                    self._condition.wait()
                    continue
                remaining = end_time - time.monotonic() if end_time is not None else 0
                if remaining <= 0:
                    raise QueueTimeout(f"queue get timed out: {self.name}")
                self._condition.wait(remaining)
            self._popped += 1
            item = self._items.popleft()
            self._condition.notify()
            return item

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()

    def clear(self) -> None:
        with self._condition:
            self._items.clear()
            self._condition.notify_all()

    def qsize(self) -> int:
        with self._condition:
            return len(self._items)

    def stats(self) -> QueueStats:
        with self._condition:
            return QueueStats(
                name=self.name,
                max_size=self.max_size,
                current_size=len(self._items),
                pushed=self._pushed,
                popped=self._popped,
                dropped_oldest=self._dropped_oldest,
                closed=self._closed,
            )


@dataclass(frozen=True)
class StageTiming:
    stage_name: str
    processed: int
    errors: int
    average_ms: float | None
    last_ms: float | None
    last_error: str | None


class RealtimeWorker(Generic[T, R]):
    """Worker thread that reads one queue, processes items and optionally forwards results."""

    def __init__(
        self,
        name: str,
        input_queue: BoundedLatestQueue[T],
        handler: Callable[[T], R | None],
        output_queue: BoundedLatestQueue[R] | None = None,
        poll_timeout_s: float = 0.05,
    ) -> None:
        self.name = name
        self.input_queue = input_queue
        self.output_queue = output_queue
        self.handler = handler
        self.poll_timeout_s = poll_timeout_s
        self._stop_event = Event()
        self._thread: Thread | None = None
        self._processed = 0
        self._errors = 0
        self._total_ms = 0.0
        self._last_ms: float | None = None
        self._last_error: str | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = Thread(target=self._run, name=f"meltpool-{self.name}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def snapshot(self) -> StageTiming:
        average = self._total_ms / self._processed if self._processed else None
        return StageTiming(
            stage_name=self.name,
            processed=self._processed,
            errors=self._errors,
            average_ms=average,
            last_ms=self._last_ms,
            last_error=self._last_error,
        )

    def _run(self) -> None:
        while not self._stop_event.is_set() or self.input_queue.qsize() > 0:
            try:
                item = self.input_queue.get(timeout=self.poll_timeout_s)
            except QueueTimeout:
                continue
            except QueueClosed:
                break

            start = time.perf_counter()
            try:
                result = self.handler(item)
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                self._processed += 1
                self._total_ms += elapsed_ms
                self._last_ms = elapsed_ms
                if result is not None and self.output_queue is not None:
                    self.output_queue.put(result)
            except Exception as exc:  # noqa: BLE001 - worker isolation boundary
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                self._errors += 1
                self._last_ms = elapsed_ms
                self._last_error = f"{type(exc).__name__}: {exc}"


@dataclass(frozen=True)
class RealtimeQueueLayout:
    capture_to_inference: BoundedLatestQueue[object]
    inference_to_measurement: BoundedLatestQueue[object]
    measurement_to_storage: BoundedLatestQueue[object]
    measurement_to_ui: BoundedLatestQueue[object]

    def close(self) -> None:
        self.capture_to_inference.close()
        self.inference_to_measurement.close()
        self.measurement_to_storage.close()
        self.measurement_to_ui.close()

    def stats(self) -> dict[str, QueueStats]:
        return {
            "capture_to_inference": self.capture_to_inference.stats(),
            "inference_to_measurement": self.inference_to_measurement.stats(),
            "measurement_to_storage": self.measurement_to_storage.stats(),
            "measurement_to_ui": self.measurement_to_ui.stats(),
        }


def create_default_realtime_queues() -> RealtimeQueueLayout:
    """Create the default finite queue layout from the technical plan."""

    return RealtimeQueueLayout(
        capture_to_inference=BoundedLatestQueue("capture_to_inference", max_size=16),
        inference_to_measurement=BoundedLatestQueue("inference_to_measurement", max_size=4),
        measurement_to_storage=BoundedLatestQueue("measurement_to_storage", max_size=64, drop_oldest=False),
        measurement_to_ui=BoundedLatestQueue("measurement_to_ui", max_size=4),
    )
