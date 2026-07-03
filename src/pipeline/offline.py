"""Offline image/video detection pipeline.

This module connects the core industrial layers without requiring a real
industrial camera or YOLO model. It is the main integration path for early
testing with images and recorded videos.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
import json
from pathlib import Path
import time as _time
from typing import Any

import numpy as np

from src.analysis.anomaly import AnomalyDetector
from src.analysis.stability import StabilityAnalyzer
from src.camera.video_source import VideoSource
from src.data.database import Database
from src.inference.model_loader import load_segmentor
from src.inference.postprocess import select_top_confident_instances
from src.judgment.rule_engine import RuleEngine
from src.judgment.thresholds import (
    load_anomaly_thresholds,
    load_recipe_thresholds,
    load_stability_thresholds,
)
from src.measurement.deviation import point_to_line_deviation, project_point_to_line, with_display_weld_center
from src.measurement.geometry import measure_pool
from src.preprocessing.calibration import undistort
from src.preprocessing.calibration_manifest import load_runtime_calibration
from src.preprocessing.denoise import gaussian_blur
from src.preprocessing.overexposure import overexposed_ratio
from src.preprocessing.roi import crop_roi
from src.types import (
    Calibration,
    DetectionRecord,
    DeviationResult,
    JudgmentResult,
    PoolGeometry,
    PoolInstance,
    PoolMetrics,
    Status,
    WeldLine,
)
from src.utils.config import load_json
from src.version import __version__

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]


@dataclass(frozen=True)
class PipelineConfig:
    calibration: Calibration
    weld_line: WeldLine
    recipe_id: str
    recipe_version: str
    model_path: str | None
    model_manifest_path: str | None
    model_version: str
    camera_id: str
    model_backend: str | None = None
    model_input_size: int | tuple[int, int] | None = None
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    device: str | None = None
    roi: tuple[int, int, int, int] | None = None
    overexposure_warning_ratio: float = 0.10


@dataclass(frozen=True)
class FrameProcessResult:
    record: DetectionRecord
    judgment: JudgmentResult
    geometry: PoolGeometry
    overlay: np.ndarray | None
    mask: np.ndarray | None = None
    pool_instances: tuple[PoolInstance, ...] = ()


@dataclass(frozen=True)
class SourceRunSummary:
    source: str
    processed_frames: int
    saved_records: int
    status_counts: dict[str, int]
    database_path: Path
    overlay_dir: Path | None
    video_path: Path | None = None
    summary_path: Path | None = None


# BGR colour palette for pool instances — cycles for any pool_id so no
# white fallback ever appears on the video overlay.
_POOL_COLORS: tuple[tuple[int, int, int], ...] = (
    (255, 0, 0),     # 0: blue         (Pool A)
    (0, 0, 255),     # 1: red          (Pool B)
)
_POOL_LABELS: dict[int, str] = {0: "A", 1: "B"}


def _mask_centroid(mask: np.ndarray) -> tuple[float, float]:
    """Return ``(cy, cx)`` centroid of a binary mask.

    Returns ``(-1.0, -1.0)`` when *mask* is empty.
    """
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return (-1.0, -1.0)
    return (float(np.mean(ys)), float(np.mean(xs)))


def _centroid_distance(
    a: tuple[float, float], b: tuple[float, float]
) -> float:
    """Euclidean pixel distance between two centroids."""
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


class _InstanceTracker:
    """Lightweight centroid-based instance tracker for stable pool_id assignment.

    Matches current-frame candidates against previous-frame pools using
    greedy centroid-distance matching so the same physical melt pool
    keeps the same ``pool_id`` across frames even when confidence
    ranking flips or masks change shape.

    Centroids move smoothly frame-to-frame, making this more robust
    than IoU-based matching for segmentation masks with jittery edges.

    When a previous pool disappears its ``pool_id`` is recycled,
    keeping pool_ids bounded within the expected instance count.
    """

    MAX_INSTANCES: int = 2
    DISTANCE_THRESHOLD: float = 300.0  # px — generous to survive brief dropouts

    def __init__(self) -> None:
        self._prev_centroids: dict[int, tuple[float, float]] = {}
        self._next_pool_id = 0
        self._freed_ids: list[int] = []  # persistent, sorted, FIFO recycled across frames

    # ------------------------------------------------------------------
    def assign(self, candidates: list) -> list[tuple[int, object]]:
        """Assign stable pool_ids to *candidates* (CandidateMask list).

        First frame / after reset: assign by confidence order (0, 1, …).
        Subsequent frames: greedy centroid-distance match to inherit
        previous pool_ids.
        """
        # ── Empty ───────────────────────────────────────────────────
        if not candidates:
            self._prev_centroids.clear()
            self._next_pool_id = 0
            self._freed_ids.clear()
            return []

        # ── Bootstrap (first frame or after reset) ──────────────────
        if not self._prev_centroids:
            self._freed_ids.clear()
            result: list[tuple[int, object]] = [
                (i, c) for i, c in enumerate(candidates[: self.MAX_INSTANCES])
            ]
            self._prev_centroids = {
                pid: _mask_centroid(c.mask)  # type: ignore[union-attr]
                for pid, c in result
            }
            self._next_pool_id = min(len(result), self.MAX_INSTANCES)
            return result

        # ── Centroid-distance matching ──────────────────────────────
        prev_ids = sorted(self._prev_centroids.keys())
        n_prev = len(prev_ids)
        n_curr = len(candidates)

        # Compute all pairwise centroid distances
        dist = np.full((n_prev, n_curr), np.inf, dtype=np.float64)
        for i, pid in enumerate(prev_ids):
            for j, cand in enumerate(candidates):
                c = _mask_centroid(cand.mask)  # type: ignore[union-attr]
                if c[0] >= 0:  # non-empty mask
                    dist[i, j] = _centroid_distance(self._prev_centroids[pid], c)

        # Greedy: pick the smallest-distance pair, remove both, repeat
        matched: dict[int, int] = {}  # prev_id → candidate_index
        used_prev: set[int] = set()
        used_curr: set[int] = set()

        for _ in range(min(n_prev, n_curr)):
            best_val = np.inf
            best_pair: tuple[int, int] | None = None
            for i, pid in enumerate(prev_ids):
                if pid in used_prev:
                    continue
                for j in range(n_curr):
                    if j in used_curr:
                        continue
                    if dist[i, j] < best_val:
                        best_val = dist[i, j]
                        best_pair = (pid, j)
            if best_pair is None or best_val > self.DISTANCE_THRESHOLD:
                break
            matched[best_pair[0]] = best_pair[1]
            used_prev.add(best_pair[0])
            used_curr.add(best_pair[1])

        # Build result
        result: list[tuple[int, object]] = []
        new_centroids: dict[int, tuple[float, float]] = {}

        # Matched — inherit previous pool_id
        for prev_id, cand_idx in matched.items():
            result.append((prev_id, candidates[cand_idx]))
            new_centroids[prev_id] = _mask_centroid(candidates[cand_idx].mask)  # type: ignore[union-attr]

        # Unmatched candidates — recycle from persistent freed_ids first,
        # then from this frame's freed prev_ids, then assign fresh (capped).
        frame_freed = sorted(set(prev_ids) - used_prev)
        for j in range(n_curr):
            if j not in used_curr:
                if self._freed_ids:
                    new_id = self._freed_ids.pop(0)
                elif frame_freed:
                    new_id = frame_freed.pop(0)
                elif self._next_pool_id < self.MAX_INSTANCES:
                    new_id = self._next_pool_id
                    self._next_pool_id += 1
                else:
                    # All valid ids (0, 1) exhausted — skip this candidate
                    continue
                result.append((new_id, candidates[j]))
                new_centroids[new_id] = _mask_centroid(candidates[j].mask)  # type: ignore[union-attr]

        # Save leftover freed ids (both persistent and this-frame) for future frames
        self._freed_ids = sorted(set(self._freed_ids + frame_freed) - set(new_centroids.keys()))

        self._prev_centroids = new_centroids
        return result

    def reset(self) -> None:
        """Reset tracking state (e.g. on source change)."""
        self._prev_centroids.clear()
        self._next_pool_id = 0
        self._freed_ids.clear()


class OfflineDetectionPipeline:
    """End-to-end detector for images and recorded videos."""

    def __init__(
        self,
        config: PipelineConfig,
        database: Database,
        create_overlay: bool = False,
        save_overlays: bool = False,
        overlay_dir: str | Path = "output/screenshots",
        persist_records: bool = True,
    ) -> None:
        self.config = config
        self.database = database
        self.segmentor = load_segmentor(
            model_path=config.model_path,
            manifest_path=config.model_manifest_path,
            model_version=config.model_version,
            backend=config.model_backend,
            input_size=config.model_input_size,
            confidence_threshold=config.confidence_threshold,
            iou_threshold=config.iou_threshold,
            device=config.device,
        )
        self._uses_classical_segmentor = self.segmentor.__class__.__name__ == "ThresholdSegmentor"
        recipe_path = "config/recipe.json"
        stability_thresholds, stability_window = load_stability_thresholds(recipe_path)
        self.anomaly_detector = AnomalyDetector(load_anomaly_thresholds(recipe_path))
        self.stability_analyzer = StabilityAnalyzer(
            window_size=stability_window,
            thresholds=stability_thresholds,
        )
        self.rule_engine = RuleEngine(load_recipe_thresholds(recipe_path))
        self.create_overlay = create_overlay or save_overlays
        self.save_overlays = save_overlays
        self.overlay_dir = Path(overlay_dir)
        self.persist_records = persist_records
        self._tracker = _InstanceTracker()
        self._area_histories: dict[int, deque[float]] = {
            0: deque(maxlen=30),
            1: deque(maxlen=30),
        }
        if save_overlays:
            self.overlay_dir.mkdir(parents=True, exist_ok=True)

    def process_frame(self, frame: np.ndarray, frame_number: int) -> FrameProcessResult:
        corrected = undistort(frame, self.config.calibration)
        roi_frame = crop_roi(corrected, self.config.roi)
        filtered = gaussian_blur(roi_frame, kernel_size=3)
        overexposed = overexposed_ratio(filtered)

        # Learned segmentation models are sensitive to blur; keep denoising only
        # for the classical threshold fallback.
        segmentation_input = filtered if self._uses_classical_segmentor else roi_frame
        t_infer = _time.perf_counter()
        segmentation = self.segmentor.predict(segmentation_input)
        t_infer = _time.perf_counter() - t_infer
        candidates = select_top_confident_instances(segmentation, max_instances=2)
        mask_empty = not candidates

        # ── No melt pool detected ──────────────────────────────────────
        if mask_empty:
            geometry = _empty_geometry()
            display_mask = np.zeros(roi_frame.shape[:2], dtype=np.uint8)
            deviation = None
            anomaly_status, anomaly_codes, _valid = self.anomaly_detector.update(None)
            stability = self.stability_analyzer.evaluate()
            codes = list(anomaly_codes) + ["NO_DETECTION"]
            if anomaly_status == Status.NG:
                codes.append("ANOMALY_NG")
            if overexposed >= self.config.overexposure_warning_ratio:
                codes.append("OVEREXPOSED")
            judgment = self.rule_engine.evaluate(
                geometry=geometry, deviation=deviation,
                confidence=segmentation.confidence, anomaly_codes=codes,
                stability_status=Status.GOOD,
            )
            overlay = (
                draw_overlay(
                    roi_frame,
                    display_mask,
                    geometry,
                    judgment.status.value,
                    deviation=deviation,
                )
                if self.create_overlay
                else None
            )
            record = _build_record(
                config=self.config, frame_number=frame_number,
                geometry=geometry, deviation=deviation,
                confidence=segmentation.confidence,
                judgment=judgment, segmentation=segmentation,
                overexposed=overexposed, stability=stability,
            )
            if self.persist_records:
                self.database.insert_detection(record)
            return FrameProcessResult(record=record, judgment=judgment, geometry=geometry, overlay=overlay, mask=display_mask)

        # ── Normal path: melt pool detected ────────────────────────────
        pool_instances: list[PoolInstance] = []
        judgments: list[JudgmentResult] = []
        primary_stability = None
        for pool_id, candidate in self._tracker.assign(candidates):
            geometry = measure_pool(candidate.mask, self.config.calibration)
            deviation = _deviation_for_geometry(geometry, self.config)
            if pool_id == 0:
                anomaly_status, anomaly_codes, _valid = self.anomaly_detector.update(geometry)
                primary_stability = self.stability_analyzer.update(
                    {
                        "width": geometry.width_px,
                        "height": geometry.height_px,
                        "area": geometry.area_px,
                        "offset": deviation.signed_deviation_px if deviation else 0.0,
                    }
                )
                codes = list(anomaly_codes)
                stability_status = primary_stability.status
            else:
                anomaly_status = Status.GOOD
                codes = []
                stability_status = Status.GOOD

            if anomaly_status == Status.NG:
                codes.append("ANOMALY_NG")
            if overexposed >= self.config.overexposure_warning_ratio:
                codes.append("OVEREXPOSED")

            judgment = self.rule_engine.evaluate(
                geometry=geometry,
                deviation=deviation,
                confidence=candidate.confidence,
                anomaly_codes=codes,
                stability_status=stability_status,
            )
            metrics = _pool_metrics(
                pool_id=pool_id,
                mask=candidate.mask,
                geometry=geometry,
                deviation=deviation,
                calibration=self.config.calibration,
                area_histories=self._area_histories,
            )
            pool_instances.append(
                PoolInstance(
                    pool_id=pool_id,
                    mask=candidate.mask,
                    confidence=candidate.confidence,
                    geometry=geometry,
                    deviation=deviation,
                    status=judgment.status,
                    metrics=metrics,
                )
            )
            judgments.append(judgment)

        primary = pool_instances[0]
        geometry = primary.geometry
        deviation = primary.deviation
        judgment = judgments[0]
        stability = primary_stability or self.stability_analyzer.evaluate()
        combined_mask = _combine_masks(tuple(instance.mask for instance in pool_instances), roi_frame.shape[:2])

        overlay_path = None
        overlay = None
        if self.create_overlay:
            overlay = draw_multi_pool_overlay(roi_frame, tuple(pool_instances))
        if self.save_overlays and overlay is not None:
            overlay_path = str(self.overlay_dir / f"frame_{frame_number:06d}_{judgment.status.value}.png")
            if cv2 is not None:
                cv2.imwrite(overlay_path, overlay)

        record = DetectionRecord(
            timestamp=datetime.now(UTC).isoformat(),
            frame_number=frame_number,
            camera_id=self.config.camera_id,
            recipe_id=self.config.recipe_id,
            geometry=geometry,
            deviation=deviation,
            confidence=primary.confidence,
            status=judgment.status,
            anomaly_codes=judgment.codes,
            software_version=__version__,
            model_version=segmentation.model_version,
            calibration_version=self.config.calibration.calibration_version,
            recipe_version=self.config.recipe_version,
            screenshot_path=overlay_path,
            extra={
                "inference_ms": segmentation.inference_ms,
                "overexposed_ratio": overexposed,
                "stability_status": stability.status.value,
                "stability_reasons": stability.reasons,
            },
        )
        if self.persist_records:
            record_id = self.database.insert_detection(record)
            self.database.insert_pool_instances(record_id, frame_number, tuple(pool_instances))
        return FrameProcessResult(
            record=record,
            judgment=judgment,
            geometry=geometry,
            overlay=overlay,
            mask=combined_mask,
            pool_instances=tuple(pool_instances),
        )


def load_pipeline_config() -> PipelineConfig:
    model_data = load_json("config/model_config.json")
    camera_data = load_json("config/camera_config.json")
    recipe_data = load_json("config/recipe.json")

    use_onnx = bool(model_data.get("use_onnx", False))
    if use_onnx:
        model_path = model_data.get("onnx_path") or model_data.get("model_path")
        backend = "onnx"
    else:
        model_path = model_data.get("model_path")
        backend = _optional_str(model_data.get("backend"))

    calibration, weld_line, _calibration_validation = load_runtime_calibration("config/calibration.json")
    return PipelineConfig(
        calibration=calibration,
        weld_line=weld_line,
        recipe_id=str(recipe_data.get("recipe_id", "recipe-default")),
        recipe_version=str(recipe_data.get("recipe_version", "recipe-default-v0")),
        model_path=model_path,
        model_manifest_path=model_data.get("model_manifest_path"),
        model_version=str(model_data.get("model_version", "model-placeholder-v0")),
        model_backend=backend,
        model_input_size=_parse_model_input_size(model_data.get("input_size")),
        confidence_threshold=float(model_data.get("confidence_threshold", 0.5)),
        iou_threshold=float(model_data.get("iou_threshold", 0.45)),
        device=_optional_str(model_data.get("device")),
        camera_id=str(camera_data.get("camera_id", "offline")),
        roi=_parse_roi(camera_data.get("roi")),
    )


def run_source(
    source: str,
    database: Database,
    limit: int | None = None,
    save_overlays: bool = False,
    export_video: str | Path | None = None,
    summary_dir: str | Path = "output/exports",
    on_frame: Any = None,
    persist_records: bool = True,
) -> SourceRunSummary:
    if cv2 is None:
        raise RuntimeError("opencv-python is required for offline source processing")

    pipeline = OfflineDetectionPipeline(
        config=load_pipeline_config(),
        database=database,
        create_overlay=save_overlays or export_video is not None,
        save_overlays=save_overlays,
        persist_records=persist_records,
    )
    source_path = Path(source)
    status_counts: dict[str, int] = {}
    processed = 0
    video_exporter = _DetectionVideoExporter(export_video, fps=_source_fps(source))

    if source_path.exists() and source_path.is_dir():
        for image_path in _iter_image_files(source_path):
            if limit is not None and processed >= limit:
                break
            frame = cv2.imread(str(image_path))
            if frame is None:
                continue
            processed += 1
            result = pipeline.process_frame(frame, frame_number=processed)
            key = result.record.status.value
            status_counts[key] = status_counts.get(key, 0) + 1
            video_exporter.write(result.overlay)
            if on_frame:
                on_frame(result)
    elif source_path.exists() and source_path.suffix.lower() in _IMAGE_SUFFIXES:
        frame = cv2.imread(str(source_path))
        if frame is None:
            raise RuntimeError(f"cannot read image source: {source}")
        result = pipeline.process_frame(frame, frame_number=1)
        status_counts[result.record.status.value] = 1
        processed = 1
        video_exporter.write(result.overlay)
        if on_frame:
            on_frame(result)
    else:
        video = VideoSource(source)
        video.open()
        try:
            while limit is None or processed < limit:
                try:
                    camera_frame = video.grab_frame()
                except EOFError:
                    break
                result = pipeline.process_frame(camera_frame.image, camera_frame.frame_number)
                processed += 1
                key = result.record.status.value
                status_counts[key] = status_counts.get(key, 0) + 1
                video_exporter.write(result.overlay)
                if on_frame:
                    on_frame(result)
        finally:
            video.close()
            video_exporter.close()

    video_exporter.close()

    summary = SourceRunSummary(
        source=source,
        processed_frames=processed,
        saved_records=processed if persist_records else 0,
        status_counts=status_counts,
        database_path=database.path,
        overlay_dir=pipeline.overlay_dir if save_overlays else None,
        video_path=video_exporter.path,
        summary_path=None,
    )
    summary_path = write_summary(summary, summary_dir=summary_dir)
    return SourceRunSummary(
        source=summary.source,
        processed_frames=summary.processed_frames,
        saved_records=summary.saved_records,
        status_counts=summary.status_counts,
        database_path=summary.database_path,
        overlay_dir=summary.overlay_dir,
        video_path=summary.video_path,
        summary_path=summary_path,
    )


def write_summary(summary: SourceRunSummary, summary_dir: str | Path = "output/exports") -> Path:
    output_dir = Path(summary_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"offline_summary_{timestamp}.json"
    data = {
        "source": summary.source,
        "processed_frames": summary.processed_frames,
        "saved_records": summary.saved_records,
        "status_counts": summary.status_counts,
        "database_path": str(summary.database_path),
        "overlay_dir": str(summary.overlay_dir) if summary.overlay_dir else None,
        "video_path": str(summary.video_path) if summary.video_path else None,
        "generated_at": datetime.now(UTC).isoformat(),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


class _DetectionVideoExporter:
    """Lazy MP4 writer for offline detection overlays."""

    def __init__(self, path: str | Path | None, fps: float = 30.0) -> None:
        self.path = Path(path) if path else None
        self.fps = fps if fps > 0 else 30.0
        self._writer = None
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, frame: np.ndarray | None) -> None:
        if self.path is None or frame is None or cv2 is None:
            return
        if frame.ndim == 2:
            frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        height, width = frame.shape[:2]
        if self._writer is None:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            self._writer = cv2.VideoWriter(str(self.path), fourcc, self.fps, (width, height))
            if not self._writer.isOpened():
                raise RuntimeError(f"cannot open export video for writing: {self.path}")
        self._writer.write(frame)

    def close(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None


def _source_fps(source: str, default: float = 30.0) -> float:
    if cv2 is None:
        return default
    path = Path(source)
    if path.exists() and path.is_dir():
        return 5.0
    if path.exists() and path.suffix.lower() in _IMAGE_SUFFIXES:
        return 1.0
    cap = cv2.VideoCapture(int(source) if str(source).isdigit() else source)
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS)) if cap.isOpened() else 0.0
        return fps if fps > 0 else default
    finally:
        cap.release()


def _deviation_for_geometry(geometry: PoolGeometry, config: PipelineConfig) -> DeviationResult | None:
    deviation = point_to_line_deviation(
        geometry.center_x,
        geometry.center_y,
        config.weld_line,
        config.calibration,
    )
    try:
        weld_center = project_point_to_line(geometry.center_x, geometry.center_y, config.weld_line)
    except ValueError:
        weld_center = None
    return with_display_weld_center(deviation, weld_center=weld_center, predicted_center=None)


def _pool_metrics(
    pool_id: int,
    mask: np.ndarray,
    geometry: PoolGeometry,
    deviation: DeviationResult | None,
    calibration: Calibration,
    area_histories: dict[int, deque[float]],
) -> PoolMetrics:
    area_value = geometry.area_mm2 if geometry.area_mm2 is not None else geometry.area_px
    history = area_histories.setdefault(pool_id, deque(maxlen=30))
    history.append(float(area_value))
    values = np.asarray(history, dtype=np.float64)
    variance = float(np.var(values)) if values.size else 0.0
    mean = float(np.mean(values)) if values.size else 0.0
    std = float(np.std(values)) if values.size else 0.0
    fluctuation = (std / mean * 100.0) if mean > 0 else 0.0
    diff_px2 = _left_right_area_diff(mask, geometry.center_x)
    return PoolMetrics(
        centroid_offset_px=deviation.signed_deviation_px if deviation else 0.0,
        centroid_offset_mm=deviation.signed_deviation_mm if deviation else None,
        left_right_area_diff_px2=diff_px2,
        left_right_area_diff_mm2=calibration.px2_to_mm2(diff_px2),
        area_sliding_variance=variance,
        area_fluctuation_percent=fluctuation,
    )


def _left_right_area_diff(mask: np.ndarray, center_x: float) -> float:
    foreground = mask > 0
    if not np.any(foreground):
        return 0.0
    xs = np.nonzero(foreground)[1]
    left = int(np.count_nonzero(xs < center_x))
    right = int(np.count_nonzero(xs >= center_x))
    return float(left - right)


def _combine_masks(masks: tuple[np.ndarray, ...], shape: tuple[int, int]) -> np.ndarray:
    if not masks:
        return np.zeros(shape, dtype=np.uint8)
    combined = np.zeros(shape, dtype=np.uint8)
    for mask in masks:
        if mask.shape == shape:
            combined = np.maximum(combined, (mask > 0).astype(np.uint8) * 255)
    return combined


def draw_multi_pool_overlay(frame: np.ndarray, instances: tuple[PoolInstance, ...]) -> np.ndarray:
    """Draw detection overlay on *frame* (mutates a copy).

    Avoids large temporary allocations — the per-pool colour layer is
    applied channel-by-channel so we never materialise a full-frame
    ``np.zeros_like`` array.
    """
    if cv2 is None:
        return frame.copy()
    if frame.ndim == 2:
        overlay = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    else:
        overlay = frame.copy()
    for instance in instances:
        mask_bool = instance.mask > 0
        if not np.any(mask_bool):
            continue
        color_bgr = _POOL_COLORS[instance.pool_id % len(_POOL_COLORS)]
        label = _POOL_LABELS.get(instance.pool_id, str(instance.pool_id))
        # ── blend colour into mask region (channel-wise, no large alloc) ──
        alpha = 0.40
        for c in range(3):
            src = overlay[mask_bool, c].astype(np.float32)
            overlay[mask_bool, c] = (src * (1.0 - alpha) + color_bgr[c] * alpha).clip(0, 255).astype(np.uint8)
        # ── bounding box, label, crosshair (lightweight cv2 calls) ──
        x, y, w, h = cv2.boundingRect(mask_bool.astype(np.uint8))
        cv2.rectangle(overlay, (x, y), (x + w, y + h), color_bgr, 2)
        text = (
            f"Pool{label} "
            f"{instance.status.value} conf:{instance.confidence:.2f}"
        )
        text_y = max(18, y - 8)
        cv2.putText(overlay, text, (x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color_bgr, 2)
        if instance.geometry.area_px > 0:
            center = (int(instance.geometry.center_x), int(instance.geometry.center_y))
            cv2.circle(overlay, center, 4, color_bgr, -1)
    return overlay


def create_mask_rgba_overlay(
    instances: tuple[PoolInstance, ...], frame_shape: tuple[int, int]
) -> np.ndarray | None:
    """Pre-compute mask-colour overlay as RGBA uint8 image.

    Returns an ``(H, W, 4)`` array where RGB holds the pool colour and
    A holds the alpha value (0 = transparent, 102 ≈ 0.4×255).  Callers
    can alpha-blend this onto successive video frames without repeating
    the per-instance mask work.

    Returns ``None`` when no instance has a non-empty mask.
    """
    h, w = frame_shape[:2]
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    any_mask = False
    for instance in instances:
        mask_bool = instance.mask > 0
        if not np.any(mask_bool):
            continue
        any_mask = True
        color_bgr = _POOL_COLORS[instance.pool_id % len(_POOL_COLORS)]
        rgba[mask_bool, 0] = color_bgr[0]  # B
        rgba[mask_bool, 1] = color_bgr[1]  # G
        rgba[mask_bool, 2] = color_bgr[2]  # R
        rgba[mask_bool, 3] = 102  # alpha = 0.4 × 255
    return rgba if any_mask else None


def blend_mask_overlay(frame: np.ndarray, mask_rgba: np.ndarray) -> np.ndarray:
    """Alpha-blend a pre-computed RGBA mask overlay onto *frame* (in-place on a copy).

    *mask_rgba* must be the ``(H, W, 4)`` array produced by
    :func:`create_mask_rgba_overlay` and match *frame* dimensions.
    """
    if frame.ndim == 2:
        overlay = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    else:
        overlay = frame.copy()
    if mask_rgba.shape[:2] != overlay.shape[:2]:
        return overlay
    alpha = mask_rgba[:, :, 3:4].astype(np.float32) / 255.0  # (H, W, 1)  → 0.0 or 0.4
    rgb = mask_rgba[:, :, :3].astype(np.float32)
    src = overlay.astype(np.float32)
    blended = src * (1.0 - alpha) + rgb * alpha
    return blended.clip(0, 255).astype(np.uint8)


def draw_instance_annotations(
    frame: np.ndarray, instances: tuple[PoolInstance, ...]
) -> np.ndarray:
    """Draw bounding-boxes, labels and crosshairs on *frame* (mutates a copy).

    This is the lightweight half of :func:`draw_multi_pool_overlay` — it does
    **no** mask blending or large allocations.  Use it together with
    :func:`blend_mask_overlay` to compose a full overlay in two passes,
    recomputing only the annotation layer when the video frame changes.
    """
    if cv2 is None:
        return frame.copy()
    if frame.ndim == 2:
        overlay = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    else:
        overlay = frame.copy()
    for instance in instances:
        mask_bool = instance.mask > 0
        if not np.any(mask_bool):
            continue
        color_bgr = _POOL_COLORS[instance.pool_id % len(_POOL_COLORS)]
        label = _POOL_LABELS.get(instance.pool_id, str(instance.pool_id))
        x, y, w, h = cv2.boundingRect(mask_bool.astype(np.uint8))
        cv2.rectangle(overlay, (x, y), (x + w, y + h), color_bgr, 2)
        text = (
            f"Pool{label} "
            f"{instance.status.value} conf:{instance.confidence:.2f}"
        )
        text_y = max(18, y - 8)
        cv2.putText(overlay, text, (x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color_bgr, 2)
        if instance.geometry.area_px > 0:
            center = (int(instance.geometry.center_x), int(instance.geometry.center_y))
            cv2.circle(overlay, center, 4, color_bgr, -1)
    return overlay


def draw_overlay(
    frame: np.ndarray,
    mask: np.ndarray,
    geometry: PoolGeometry,
    status: str,
    deviation: DeviationResult | None = None,
) -> np.ndarray:
    if cv2 is None:
        return frame.copy()
    if frame.ndim == 2:
        overlay = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    else:
        overlay = frame.copy()
    color = {
        "GOOD": (0, 180, 0),
        "WARNING": (0, 220, 220),
        "NG": (0, 0, 255),
        "ERROR": (255, 0, 0),
    }.get(status, (0, 255, 255))  # yellow fallback instead of white
    red = np.zeros_like(overlay)
    red[:, :, 2] = 255
    mask_bool = mask > 0
    overlay[mask_bool] = (0.55 * overlay[mask_bool] + 0.45 * red[mask_bool]).astype(np.uint8)
    # Only draw the center crosshair when a valid melt pool was detected.
    has_valid_geometry = geometry.area_px > 0
    if has_valid_geometry:
        x, y, w, h = cv2.boundingRect(mask_bool.astype(np.uint8))
        cv2.rectangle(overlay, (x, y), (x + w, y + h), color, 2)
        center = (int(geometry.center_x), int(geometry.center_y))
        cv2.circle(overlay, center, 4, (0, 255, 0), -1)
    text_color = color
    cv2.putText(overlay, f"Status: {status}", (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, text_color, 2)
    dev_text = _format_signed_deviation_text(deviation)
    cv2.putText(
        overlay,
        f"W:{geometry.width_px:.1f}px H:{geometry.height_px:.1f}px A:{geometry.area_px:.1f}px",
        (16, 62),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        text_color,
        2,
    )
    cv2.putText(
        overlay,
        f"Signed Deviation:{dev_text}",
        (16, 90),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        text_color,
        2,
    )
    return overlay


def _format_signed_deviation_text(deviation: DeviationResult | None) -> str:
    """Format signed current-center deviation for overlay display."""

    if deviation is None:
        return "--"
    if deviation.signed_deviation_mm is None:
        return f"{deviation.signed_deviation_px:.2f}px"
    return f"{deviation.signed_deviation_px:.2f}px/{deviation.signed_deviation_mm:.3f}mm"


def _format_max_deviation_text(
    geometry: PoolGeometry,
    deviation: DeviationResult | None,
) -> str:
    """Format deviation as a width-relative percentage for overlay display."""
    if deviation is None or geometry.width_px <= 0:
        return "--"
    return f"{(deviation.deviation_px / geometry.width_px) * 100.0:.1f}%"


def _empty_geometry() -> PoolGeometry:
    """Return a zero-valued PoolGeometry for frames where no melt pool was detected."""
    return PoolGeometry(
        width_px=0.0, height_px=0.0, area_px=0.0, perimeter_px=0.0,
        center_x=0.0, center_y=0.0, circularity=0.0, aspect_ratio=0.0, angle_deg=0.0,
    )


def _build_record(
    config: PipelineConfig,
    frame_number: int,
    geometry: PoolGeometry,
    deviation: DeviationResult | None,
    confidence: float,
    judgment: JudgmentResult,
    segmentation,
    overexposed: float,
    stability,
) -> DetectionRecord:
    """Build a DetectionRecord without duplicating the constructor call."""
    return DetectionRecord(
        timestamp=datetime.now(UTC).isoformat(),
        frame_number=frame_number,
        camera_id=config.camera_id,
        recipe_id=config.recipe_id,
        geometry=geometry,
        deviation=deviation,
        confidence=confidence,
        status=judgment.status,
        anomaly_codes=judgment.codes,
        software_version=__version__,
        model_version=segmentation.model_version,
        calibration_version=config.calibration.calibration_version,
        recipe_version=config.recipe_version,
        screenshot_path=None,
        extra={
            "inference_ms": segmentation.inference_ms,
            "overexposed_ratio": overexposed,
            "stability_status": stability.status.value,
            "stability_reasons": stability.reasons,
        },
    )


def _parse_roi(value: Any) -> tuple[int, int, int, int] | None:
    if value is None:
        return None
    if isinstance(value, list) and len(value) == 4:
        return tuple(int(v) for v in value)
    if isinstance(value, dict):
        return (
            int(value["x"]),
            int(value["y"]),
            int(value["width"]),
            int(value["height"]),
        )
    return None


def _parse_model_input_size(value: Any) -> int | tuple[int, int] | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, list) and len(value) == 2:
        return int(value[0]), int(value[1])
    if isinstance(value, dict):
        width = value.get("width")
        height = value.get("height")
        if width is not None and height is not None:
            return int(width), int(height)
    return None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def _iter_image_files(directory: Path) -> list[Path]:
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES)
