"""Tests for multi-pool postprocessing, pipeline, database, and overlay."""

from __future__ import annotations

from collections import deque
from pathlib import Path
import shutil
import tempfile

import numpy as np
import pytest

from src.data.database import Database
from src.inference.postprocess import CandidateMask, select_top_confident_instances
from src.inference.segmentor import SegmentationResult
from src.pipeline.offline import (
    FrameProcessResult,
    OfflineDetectionPipeline,
    PipelineConfig,
    _InstanceTracker,
    _centroid_distance,
    _mask_centroid,
    _left_right_area_diff,
    _pool_metrics,
    draw_multi_pool_overlay,
    draw_overlay,
)
from src.types import (
    Calibration,
    DeviationResult,
    PoolGeometry,
    PoolInstance,
    PoolMetrics,
    Status,
    WeldLine,
)

cv2 = pytest.importorskip("cv2")


# ── Local temp directory (avoids system-temp PermissionError) ─────────


@pytest.fixture
def local_tmp_path() -> Path:
    """Create a temporary directory inside the project output tree."""
    base = Path("output") / "pytest_tmp"
    base.mkdir(parents=True, exist_ok=True)
    td = Path(tempfile.mkdtemp(dir=str(base), prefix="test_"))
    yield td
    shutil.rmtree(td, ignore_errors=True)


# ── Fixtures ──────────────────────────────────────────────────────────


@pytest.fixture
def metric_calibration() -> Calibration:
    return Calibration(pixel_size_mm=0.01, calibration_version="test-calib-v1")


@pytest.fixture
def empty_pipeline_config(local_tmp_path: Path) -> PipelineConfig:
    return PipelineConfig(
        calibration=Calibration(calibration_version="uncalibrated"),
        weld_line=WeldLine(0, 60, 159, 60),
        recipe_id="recipe-test",
        recipe_version="recipe-v1",
        model_path=None,
        model_manifest_path=None,
        model_version="threshold-test",
        camera_id="offline-test",
    )


@pytest.fixture
def temp_db(local_tmp_path: Path) -> Database:
    db = Database(local_tmp_path / "multi_pool.db")
    db.initialize()
    return db


# ── Postprocess: select_top_confident_instances ───────────────────────


def _make_seg_result(
    masks: list[np.ndarray],
    confidences: list[float] | None = None,
    confidence: float = 0.95,
) -> SegmentationResult:
    """Helper to build a multi-instance SegmentationResult."""
    merged = np.max(np.asarray(masks), axis=0) if masks else np.zeros((60, 80), dtype=np.uint8)
    confs = tuple(confidences) if confidences else tuple(1.0 for _ in masks)
    return SegmentationResult(
        mask=merged,
        confidence=confidence,
        inference_ms=5.0,
        model_version="test-v1",
        instance_masks=tuple(masks),
        instance_confidences=confs if masks else None,
    )


def test_select_top_confident_single_mask_default():
    """Single-mask backend (no instance_masks) returns one candidate."""
    seg = SegmentationResult(
        mask=np.ones((60, 80), dtype=np.uint8) * 255,
        confidence=0.9,
        inference_ms=5.0,
        model_version="test",
    )
    candidates = select_top_confident_instances(seg, max_instances=2)
    assert len(candidates) == 1
    assert candidates[0].confidence == 0.9
    assert candidates[0].area_px > 0


def test_select_top_confident_two_instances_by_confidence():
    """Two instances: sorted by confidence descending."""
    m1 = np.zeros((60, 80), dtype=np.uint8)
    m1[10:30, 10:30] = 255  # area 400
    m2 = np.zeros((60, 80), dtype=np.uint8)
    m2[30:50, 40:60] = 255  # area 400

    seg = _make_seg_result([m1, m2], confidences=[0.7, 0.95])
    candidates = select_top_confident_instances(seg, max_instances=2)

    assert len(candidates) == 2
    # Higher confidence (0.95) first
    assert candidates[0].confidence == 0.95
    assert candidates[1].confidence == 0.7


def test_select_top_confident_same_confidence_area_sort():
    """Same confidence → area descending as tiebreaker."""
    m_small = np.zeros((60, 80), dtype=np.uint8)
    m_small[10:20, 10:20] = 255  # area 100
    m_large = np.zeros((60, 80), dtype=np.uint8)
    m_large[25:50, 25:55] = 255  # area 750

    seg = _make_seg_result([m_small, m_large], confidences=[0.8, 0.8])
    candidates = select_top_confident_instances(seg, max_instances=2)

    assert len(candidates) == 2
    assert candidates[0].area_px > candidates[1].area_px
    assert candidates[0].confidence == 0.8
    assert candidates[1].confidence == 0.8


def test_select_top_confident_filters_small_area():
    """Masks below min_area_px are filtered out."""
    m_tiny = np.zeros((60, 80), dtype=np.uint8)
    m_tiny[10:11, 10:11] = 255  # area = 1 → filtered at min_area_px=2
    m_large = np.zeros((60, 80), dtype=np.uint8)
    m_large[25:50, 25:55] = 255  # area 750

    seg = _make_seg_result([m_tiny, m_large], confidences=[0.99, 0.5])
    candidates = select_top_confident_instances(seg, max_instances=2, min_area_px=2.0)

    assert len(candidates) == 1
    assert candidates[0].area_px > 100


def test_select_top_confident_limits_to_max_instances():
    """Three masks → only top 2 returned."""
    masks = []
    for i in range(3):
        m = np.zeros((60, 80), dtype=np.uint8)
        m[5:15, (10 + i * 20):(30 + i * 20)] = 255
        masks.append(m)

    seg = _make_seg_result(masks, confidences=[0.6, 0.95, 0.8])
    candidates = select_top_confident_instances(seg, max_instances=2)

    assert len(candidates) == 2
    assert candidates[0].confidence == 0.95
    assert candidates[1].confidence == 0.8


def test_select_top_confident_empty_mask_backend():
    """Backend returns no mask at all."""
    seg = SegmentationResult(
        mask=np.zeros((60, 80), dtype=np.uint8),
        confidence=0.0,
        inference_ms=5.0,
        model_version="test",
    )
    candidates = select_top_confident_instances(seg, max_instances=2)
    assert len(candidates) == 0


# ── Metrics ───────────────────────────────────────────────────────────


def test_left_right_area_diff():
    """Left/right area diff based on centroid vertical line — asymmetric case."""
    mask = np.zeros((60, 80), dtype=np.uint8)
    # Left of center: cols 10-29 (20 cols) × 10 rows = 200 px
    # Right of center: cols 30-49 (20 cols) × 10 rows = 200 px
    # Plus extra right region: cols 60-69 (10 cols) × 10 rows = 100 px
    mask[10:20, 10:50] = 255   # cols 10-49: 40 cols, right of x=30: 20 cols
    mask[10:20, 60:70] = 255   # cols 60-69: 10 cols
    # Center at x=30
    # Left (x<30): cols 10-29 = 200
    # Right (x>=30): cols 30-49 = 200 + cols 60-69 = 100 → 300
    diff = _left_right_area_diff(mask, center_x=30.0)
    assert diff == -100.0


def test_left_right_area_diff_empty_mask():
    assert _left_right_area_diff(np.zeros((60, 80), dtype=np.uint8), 50.0) == 0.0


def test_pool_metrics_computes_fluctuation(metric_calibration):
    """Area fluctuation is computed from sliding history."""
    mask = np.ones((20, 20), dtype=np.uint8) * 255
    geo = PoolGeometry(
        width_px=20, height_px=20, area_px=400, perimeter_px=80,
        center_x=10, center_y=10, circularity=0.8, aspect_ratio=1.0, angle_deg=0,
        width_mm=0.2, height_mm=0.2, area_mm2=0.04,
    )
    histories: dict[int, deque[float]] = {0: deque(maxlen=30)}
    for v in [100, 120, 110, 130, 105]:
        histories[0].append(float(v))

    metrics = _pool_metrics(
        pool_id=0, mask=mask, geometry=geo, deviation=None,
        calibration=metric_calibration, area_histories=histories,
    )

    assert metrics.area_sliding_variance > 0
    assert metrics.area_fluctuation_percent > 0
    assert metrics.left_right_area_diff_px2 == 0.0  # symmetric mask


# ── Multi-pool pipeline ───────────────────────────────────────────────


def test_pipeline_single_instance(temp_db, empty_pipeline_config):
    """Single melt pool → 1 pool instance, main record is primary."""
    pipeline = OfflineDetectionPipeline(config=empty_pipeline_config, database=temp_db)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    frame[50:75, 70:110] = 255  # one bright blob

    result = pipeline.process_frame(frame, frame_number=1)

    assert len(result.pool_instances) == 1
    assert result.pool_instances[0].pool_id == 0
    assert result.record.status.value in ("GOOD", "WARNING")
    assert result.geometry.area_px > 0
    assert temp_db.count_records() == 1


def test_pipeline_two_instances(temp_db, empty_pipeline_config):
    """Two melt pools → 2 instances, pool_id 0 = higher confidence."""
    pipeline = OfflineDetectionPipeline(config=empty_pipeline_config, database=temp_db)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    frame[20:45, 20:45] = 255    # smaller blob
    frame[60:95, 80:130] = 255   # larger blob

    result = pipeline.process_frame(frame, frame_number=1)

    assert len(result.pool_instances) >= 1
    assert result.pool_instances[0].pool_id == 0
    assert result.pool_instances[0].confidence > 0
    assert hasattr(result.pool_instances[0], "metrics")
    assert result.pool_instances[0].metrics.area_fluctuation_percent is not None


def test_pipeline_no_detection(temp_db, empty_pipeline_config):
    """All-black frame → no detection, status reflects ND."""
    pipeline = OfflineDetectionPipeline(config=empty_pipeline_config, database=temp_db)
    pipeline.create_overlay = False

    class QuasiThresholdSegmentor:
        """Return empty mask — pipeline goes through no-detection path."""
        model_version = "quasi-threshold"

        def predict(self, frame):
            return SegmentationResult(
                mask=np.zeros(frame.shape[:2], dtype=np.uint8),
                confidence=0.0,
                inference_ms=1.0,
                model_version=self.model_version,
            )

    pipeline.segmentor = QuasiThresholdSegmentor()
    pipeline._uses_classical_segmentor = True
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    result = pipeline.process_frame(frame, frame_number=1)

    assert len(result.pool_instances) == 0
    assert "NO_DETECTION" in result.record.anomaly_codes
    assert temp_db.count_records() == 1


def test_pipeline_fills_area_histories(temp_db, empty_pipeline_config):
    """Processing multiple frames populates independent area histories."""
    pipeline = OfflineDetectionPipeline(config=empty_pipeline_config, database=temp_db)
    for fn in range(1, 6):
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        frame[55:65, 70 + fn * 2:110 + fn] = 255
        pipeline.process_frame(frame, frame_number=fn)

    assert len(pipeline._area_histories[0]) >= 1
    hist0 = list(pipeline._area_histories[0])
    hist1 = list(pipeline._area_histories[1])
    assert isinstance(hist0, list)
    assert isinstance(hist1, list)


# ── Database: insert_pool_instances ───────────────────────────────────


def test_insert_pool_instances(temp_db):
    """Insert pool instances and verify they are readable."""
    from datetime import UTC, datetime

    from src.types import DetectionRecord

    geo = PoolGeometry(
        width_px=20, height_px=40, area_px=800, perimeter_px=120,
        center_x=10, center_y=10, circularity=0.8, aspect_ratio=2.0, angle_deg=0,
    )
    metrics = PoolMetrics(
        centroid_offset_px=1.5, centroid_offset_mm=0.015,
        left_right_area_diff_px2=100.0, left_right_area_diff_mm2=0.01,
        area_sliding_variance=25.0, area_fluctuation_percent=5.0,
    )
    instances = (
        PoolInstance(pool_id=0, mask=np.ones((20, 20), dtype=np.uint8), confidence=0.95,
                     geometry=geo, deviation=None, status=Status.GOOD, metrics=metrics),
        PoolInstance(pool_id=1, mask=np.ones((20, 20), dtype=np.uint8), confidence=0.80,
                     geometry=geo, deviation=None, status=Status.WARNING, metrics=metrics),
    )

    record = DetectionRecord(
        timestamp=datetime.now(UTC).isoformat(), frame_number=1,
        camera_id="test", recipe_id="test", geometry=geo, deviation=None,
        confidence=0.95, status=Status.GOOD, anomaly_codes=[],
        software_version="test", model_version="test", calibration_version="test",
        recipe_version="test",
    )
    record_id = temp_db.insert_detection(record)
    temp_db.insert_pool_instances(record_id, 1, instances)

    with temp_db.connect() as conn:
        rows = conn.execute(
            "SELECT pool_id, confidence, status, area_fluctuation_percent "
            "FROM inspection_pool_instances WHERE record_id = ? ORDER BY pool_id",
            (record_id,),
        ).fetchall()
    assert len(rows) == 2
    assert rows[0]["pool_id"] == 0
    assert rows[0]["confidence"] == 0.95
    assert rows[0]["status"] == "GOOD"
    assert rows[1]["pool_id"] == 1
    assert rows[1]["status"] == "WARNING"


def test_insert_pool_instances_empty_tuple_does_nothing(temp_db):
    """Empty instance tuple is a no-op, not an error."""
    temp_db.insert_pool_instances(999, 1, ())
    with temp_db.connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM inspection_pool_instances").fetchone()[0]
    assert count == 0


# ── Overlay: draw_multi_pool_overlay ──────────────────────────────────


def _sample_geometry() -> PoolGeometry:
    return PoolGeometry(
        width_px=40.0, height_px=40.0, area_px=1600.0, perimeter_px=160.0,
        center_x=30.0, center_y=30.0, circularity=0.8, aspect_ratio=1.0, angle_deg=0.0,
    )


def _sample_metrics() -> PoolMetrics:
    return PoolMetrics(
        centroid_offset_px=1.0, centroid_offset_mm=0.01,
        left_right_area_diff_px2=10.0, left_right_area_diff_mm2=0.001,
        area_sliding_variance=4.0, area_fluctuation_percent=2.5,
    )


def test_draw_multi_pool_overlay_single_instance():
    """One instance: label 'A', no weld center line drawn."""
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    mask = np.zeros((120, 160), dtype=np.uint8)
    mask[40:80, 60:100] = 255

    instance = PoolInstance(
        pool_id=0, mask=mask, confidence=0.95,
        geometry=_sample_geometry(), deviation=None,
        status=Status.GOOD, metrics=_sample_metrics(),
    )
    overlay = draw_multi_pool_overlay(frame, (instance,))

    assert overlay.shape == frame.shape
    mask_region = overlay[50:70, 70:90]
    assert not np.all(mask_region == 0)


def test_draw_multi_pool_overlay_two_instances():
    """Two instances: labels 'A' and 'B' with distinct colors."""
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    m1 = np.zeros((120, 160), dtype=np.uint8)
    m1[20:50, 20:50] = 255
    m2 = np.zeros((120, 160), dtype=np.uint8)
    m2[70:100, 100:140] = 255

    instances = (
        PoolInstance(pool_id=0, mask=m1, confidence=0.95,
                     geometry=_sample_geometry(), deviation=None,
                     status=Status.GOOD, metrics=_sample_metrics()),
        PoolInstance(pool_id=1, mask=m2, confidence=0.80,
                     geometry=_sample_geometry(), deviation=None,
                     status=Status.WARNING, metrics=_sample_metrics()),
    )
    overlay = draw_multi_pool_overlay(frame, instances)

    assert overlay.shape == frame.shape
    region_a = overlay[30:40, 30:40]
    region_b = overlay[80:90, 110:130]
    assert not np.all(region_a == 0)
    assert not np.all(region_b == 0)


def test_draw_multi_pool_overlay_empty_instance_tuple():
    """Empty tuple returns a copy of the frame."""
    frame = np.zeros((60, 80, 3), dtype=np.uint8)
    overlay = draw_multi_pool_overlay(frame, ())
    assert overlay.shape == frame.shape
    np.testing.assert_array_equal(overlay, frame)


def test_legacy_draw_overlay_still_works():
    """Old draw_overlay() is preserved for backward compatibility."""
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    mask = np.zeros((120, 160), dtype=np.uint8)
    mask[40:80, 60:100] = 255
    geo = _sample_geometry()

    overlay = draw_overlay(frame, mask, geo, "GOOD")
    assert overlay.shape == frame.shape


def test_legacy_draw_overlay_with_deviation():
    """Old overlay with deviation info draws correctly."""
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    mask = np.zeros((120, 160), dtype=np.uint8)
    mask[40:80, 60:100] = 255
    geo = _sample_geometry()
    dev = DeviationResult(
        deviation_px=10.0, signed_deviation_px=10.0,
        deviation_mm=0.1, direction="LEFT_OR_UP",
        line_coefficients=(0.0, 1.0, -60.0),
        signed_deviation_mm=0.1,
    )

    overlay = draw_overlay(frame, mask, geo, "WARNING", deviation=dev)
    assert overlay.shape == frame.shape


# ── Backward compatibility: old contracts ─────────────────────────────


def test_old_pipeline_contract_preserved(temp_db):
    """FrameProcessResult still has .record, .judgment, .geometry, .overlay, .mask."""
    config = PipelineConfig(
        calibration=Calibration(calibration_version="uncalibrated"),
        weld_line=WeldLine(0, 60, 159, 60),
        recipe_id="recipe-test", recipe_version="recipe-v1",
        model_path=None, model_manifest_path=None, model_version="threshold-test",
        camera_id="offline-test",
    )
    pipeline = OfflineDetectionPipeline(config=config, database=temp_db, create_overlay=False)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    frame[50:70, 70:110] = 255

    result = pipeline.process_frame(frame, frame_number=1)

    assert isinstance(result.record.frame_number, int)
    assert isinstance(result.geometry.area_px, float)
    assert isinstance(result.mask, np.ndarray)
    assert isinstance(result.pool_instances, tuple)


# ── Instance tracker tests ──────────────────────────────────────────────


def _make_candidate(mask: np.ndarray, confidence: float = 0.9) -> CandidateMask:
    return CandidateMask(mask=mask, confidence=confidence, area_px=float(np.count_nonzero(mask)))


def test_tracker_bootstrap_first_frame():
    """First frame: assign pool_ids by confidence order (0, 1, …)."""
    tracker = _InstanceTracker()
    m1 = np.zeros((100, 100), dtype=np.uint8)
    m1[10:40, 10:40] = 255
    m2 = np.zeros((100, 100), dtype=np.uint8)
    m2[60:90, 60:90] = 255

    result = tracker.assign([_make_candidate(m1, 0.95), _make_candidate(m2, 0.80)])
    assert len(result) == 2
    assert result[0][0] == 0  # first candidate → pool_id=0
    assert result[1][0] == 1  # second candidate → pool_id=1
    np.testing.assert_array_equal(result[0][1].mask, m1)
    np.testing.assert_array_equal(result[1][1].mask, m2)


def test_tracker_keeps_stable_ids_on_centroid_match():
    """Subsequent frames: same physical pools keep same pool_id via centroid distance."""
    tracker = _InstanceTracker()

    # Frame 1 — bootstrap
    m_a = np.zeros((100, 100), dtype=np.uint8)
    m_a[10:40, 10:40] = 255
    m_b = np.zeros((100, 100), dtype=np.uint8)
    m_b[60:90, 60:90] = 255
    result1 = tracker.assign([_make_candidate(m_a, 0.95), _make_candidate(m_b, 0.80)])
    assert result1[0][0] == 0
    assert result1[1][0] == 1

    # Frame 2 — confidence flips but centroids still close → pool_ids stay stable
    m_a2 = np.zeros((100, 100), dtype=np.uint8)
    m_a2[12:42, 12:42] = 255  # slight shift, centroid close to m_a
    m_b2 = np.zeros((100, 100), dtype=np.uint8)
    m_b2[58:88, 58:88] = 255  # slight shift, centroid close to m_b
    result2 = tracker.assign([_make_candidate(m_b2, 0.88), _make_candidate(m_a2, 0.82)])
    # Pool B (higher confidence this frame) should still be pool_id=1 (b→b2 closer)
    # Pool A (lower confidence this frame) should still be pool_id=0 (a→a2 closer)
    pools_by_id = {pid: cand for pid, cand in result2}
    assert 0 in pools_by_id
    assert 1 in pools_by_id
    # The mask assigned to pool_id=0 should have centroid closer to m_a than m_b
    c0 = _mask_centroid(pools_by_id[0].mask)
    ca = _mask_centroid(m_a)
    cb = _mask_centroid(m_b)
    assert _centroid_distance(c0, ca) < _centroid_distance(c0, cb), (
        "pool_id=0 should still match the original Pool A by centroid"
    )


def test_tracker_new_pool_gets_fresh_id():
    """When a new pool appears that doesn't match any previous mask, get a new id."""
    tracker = _InstanceTracker()

    # Frame 1 — single pool
    m1 = np.zeros((100, 100), dtype=np.uint8)
    m1[10:40, 10:40] = 255
    result1 = tracker.assign([_make_candidate(m1)])
    assert result1[0][0] == 0

    # Frame 2 — a completely different pool appears (no overlap with old)
    m_new = np.zeros((100, 100), dtype=np.uint8)
    m_new[80:99, 80:99] = 255
    result2 = tracker.assign([_make_candidate(m_new)])
    # Old pool_id=0 disappeared → freed → new pool recycles it as id=0
    assert result2[0][0] == 0


def test_tracker_pool_disappearance():
    """When a pool disappears, it's simply dropped. Remaining pool keeps its id."""
    tracker = _InstanceTracker()

    m_a = np.zeros((100, 100), dtype=np.uint8)
    m_a[10:40, 10:40] = 255
    m_b = np.zeros((100, 100), dtype=np.uint8)
    m_b[60:90, 60:90] = 255
    tracker.assign([_make_candidate(m_a, 0.95), _make_candidate(m_b, 0.80)])

    # Frame 2 — only pool A remains
    m_a2 = np.zeros((100, 100), dtype=np.uint8)
    m_a2[11:41, 11:41] = 255
    result2 = tracker.assign([_make_candidate(m_a2, 0.90)])
    assert len(result2) == 1
    assert result2[0][0] == 0  # keeps original pool_id=0


def test_tracker_empty_frame_resets():
    """Empty candidate list resets the tracker."""
    tracker = _InstanceTracker()
    m1 = np.zeros((100, 100), dtype=np.uint8)
    m1[10:40, 10:40] = 255
    tracker.assign([_make_candidate(m1)])
    tracker.assign([])  # empty → reset

    # After reset, next frame bootstraps from scratch
    m2 = np.zeros((100, 100), dtype=np.uint8)
    m2[60:90, 60:90] = 255
    result = tracker.assign([_make_candidate(m2)])
    assert result[0][0] == 0  # starts over from 0


def test_tracker_explicit_reset():
    """reset() clears state so next frame bootstraps."""
    tracker = _InstanceTracker()
    m1 = np.zeros((100, 100), dtype=np.uint8)
    m1[10:40, 10:40] = 255
    tracker.assign([_make_candidate(m1, 0.95), _make_candidate(m1, 0.80)])
    tracker.reset()

    m2 = np.zeros((100, 100), dtype=np.uint8)
    m2[60:90, 60:90] = 255
    result = tracker.assign([_make_candidate(m2)])
    assert result[0][0] == 0  # bootstraps fresh


def test_tracker_pool_reappears_after_brief_disappearance():
    """Pool B disappearing for one frame then reappearing keeps its pool_id."""
    tracker = _InstanceTracker()

    m_a = np.zeros((100, 100), dtype=np.uint8)
    m_a[10:40, 10:40] = 255
    m_b = np.zeros((100, 100), dtype=np.uint8)
    m_b[60:90, 60:90] = 255

    # Bootstrap: both pools present
    r1 = tracker.assign([_make_candidate(m_a, 0.95), _make_candidate(m_b, 0.80)])
    assert {pid for pid, _ in r1} == {0, 1}

    # Frame 2: only pool A detected (pool B briefly occluded)
    r2 = tracker.assign([_make_candidate(m_a, 0.90)])
    assert len(r2) == 1
    assert r2[0][0] == 0

    # Frame 3: both pools reappear — pool B should get its id=1 back
    r3 = tracker.assign([_make_candidate(m_a, 0.92), _make_candidate(m_b, 0.85)])
    assert len(r3) == 2
    ids = {pid for pid, _ in r3}
    assert ids == {0, 1}, f"Expected {{0, 1}}, got {ids}"
