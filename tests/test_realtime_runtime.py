from __future__ import annotations

import time
from threading import Thread

import pytest

from src.runtime.realtime import (
    BoundedLatestQueue,
    QueueClosed,
    RealtimeWorker,
    create_default_realtime_queues,
)


def test_bounded_latest_queue_drops_oldest_item_when_full():
    queue: BoundedLatestQueue[int] = BoundedLatestQueue("test", max_size=2)

    queue.put(1)
    queue.put(2)
    queue.put(3)

    assert queue.get(timeout=0.01) == 2
    assert queue.get(timeout=0.01) == 3
    stats = queue.stats()
    assert stats.pushed == 3
    assert stats.popped == 2
    assert stats.dropped_oldest == 1


def test_realtime_worker_processes_and_forwards_items():
    input_queue: BoundedLatestQueue[int] = BoundedLatestQueue("input", max_size=8)
    output_queue: BoundedLatestQueue[int] = BoundedLatestQueue("output", max_size=8)
    worker = RealtimeWorker("double", input_queue, lambda value: value * 2, output_queue)

    worker.start()
    input_queue.put(2)
    input_queue.put(3)
    time.sleep(0.05)
    worker.stop()
    worker.join(timeout=1)

    results = {output_queue.get(timeout=0.01), output_queue.get(timeout=0.01)}
    assert results == {4, 6}
    timing = worker.snapshot()
    assert timing.processed == 2
    assert timing.errors == 0
    assert timing.average_ms is not None


def test_realtime_worker_isolates_handler_errors():
    input_queue: BoundedLatestQueue[int] = BoundedLatestQueue("input", max_size=8)

    def handler(value: int) -> int:
        if value == 2:
            raise ValueError("bad frame")
        return value

    worker = RealtimeWorker("fragile", input_queue, handler)
    worker.start()
    input_queue.put(1)
    input_queue.put(2)
    input_queue.put(3)
    time.sleep(0.05)
    worker.stop()
    worker.join(timeout=1)

    timing = worker.snapshot()
    assert timing.processed == 2
    assert timing.errors == 1
    assert timing.last_error is not None
    assert "ValueError" in timing.last_error


def test_default_realtime_queue_layout_matches_plan_limits():
    queues = create_default_realtime_queues()
    stats = queues.stats()

    assert stats["capture_to_inference"].max_size == 16
    assert stats["inference_to_measurement"].max_size == 4
    assert stats["measurement_to_storage"].max_size == 64
    assert stats["measurement_to_storage"].dropped_oldest == 0
    assert stats["measurement_to_ui"].max_size == 4


def test_closed_queue_rejects_put_and_unblocks_get():
    queue: BoundedLatestQueue[int] = BoundedLatestQueue("closed", max_size=1)
    queue.close()

    with pytest.raises(QueueClosed):
        queue.put(1)
    with pytest.raises(QueueClosed):
        queue.get(timeout=0.01)


def test_storage_queue_waits_instead_of_dropping_records():
    queue: BoundedLatestQueue[int] = BoundedLatestQueue("storage", max_size=1, drop_oldest=False)
    inserted: list[str] = []

    queue.put(1)

    def put_second_item() -> None:
        queue.put(2)
        inserted.append("done")

    producer = Thread(target=put_second_item)
    producer.start()
    time.sleep(0.05)

    assert inserted == []
    assert queue.stats().dropped_oldest == 0
    assert queue.get(timeout=0.01) == 1

    producer.join(timeout=1)
    assert inserted == ["done"]
    assert queue.get(timeout=0.01) == 2
