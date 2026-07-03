"""Optional inference backend adapters.

The production system can install ONNX Runtime, Ultralytics or TensorRT
without changing the pipeline code. When a backend dependency is missing,
the loader can fall back to the deterministic threshold segmentor.
"""

from __future__ import annotations

from pathlib import Path
import time
from typing import Any

import numpy as np

from src.inference.segmentor import SegmentationResult

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]


class InferenceBackendUnavailable(RuntimeError):
    """Raised when a requested model backend cannot be started."""


class OnnxRuntimeSegmentor:
    """Segmentation adapter for ONNX Runtime models."""

    def __init__(
        self,
        model_path: str | Path,
        model_version: str,
        input_width: int = 640,
        input_height: int = 640,
        confidence_threshold: float = 0.5,
        providers: list[str] | None = None,
    ) -> None:
        if cv2 is None:
            raise InferenceBackendUnavailable("opencv-python is required for ONNX preprocessing")
        try:
            import onnxruntime as ort
        except ImportError as exc:  # pragma: no cover - depends on optional package
            raise InferenceBackendUnavailable("onnxruntime is not installed") from exc

        model_file = Path(model_path)
        if not model_file.exists():
            raise InferenceBackendUnavailable(f"ONNX model file not found: {model_file}")
        if input_width <= 0 or input_height <= 0:
            raise ValueError("input_width and input_height must be positive")

        self.model_path = model_file
        self.model_version = model_version
        self.input_width = input_width
        self.input_height = input_height
        self.confidence_threshold = confidence_threshold
        self.session = ort.InferenceSession(
            str(model_file),
            providers=providers or ["CUDAExecutionProvider", "CPUExecutionProvider"],
        )
        self.input_name = self.session.get_inputs()[0].name

        # Letterbox state – populated by _preprocess, consumed by _parse_outputs
        self._lb_scale: float = 1.0
        self._lb_dw: int = 0
        self._lb_dh: int = 0
        self._lb_new_w: int = 0
        self._lb_new_h: int = 0

    def predict(self, frame: np.ndarray) -> SegmentationResult:
        start = time.perf_counter()
        tensor = self._preprocess(frame)
        outputs = self.session.run(None, {self.input_name: tensor})
        mask, confidence, instance_masks, instance_confidences = self._parse_outputs(
            outputs, frame.shape[:2]
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SegmentationResult(
            mask=mask,
            confidence=confidence,
            inference_ms=elapsed_ms,
            model_version=self.model_version,
            instance_masks=instance_masks,
            instance_confidences=instance_confidences,
        )

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Letterbox *frame* to the model input size while preserving aspect ratio.

        Stores the letterbox geometry so ``_parse_outputs`` can map coordinates
        back to the original frame space.
        """
        h, w = frame.shape[:2]

        # Scale so the longest side fits the target, then pad to square
        scale = self.input_width / max(w, h)
        new_w, new_h = int(w * scale), int(h * scale)
        dw, dh = (self.input_width - new_w) // 2, (self.input_height - new_h) // 2

        # Resize & letterbox
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.full(
            (self.input_height, self.input_width, 3), 114, dtype=np.uint8
        )
        canvas[dh:dh + new_h, dw:dw + new_w] = resized

        # Store for coordinate mapping
        self._lb_scale = scale
        self._lb_dw = dw
        self._lb_dh = dh
        self._lb_new_w = new_w
        self._lb_new_h = new_h

        # HWC → RGB → NCHW float32
        if canvas.ndim == 2:
            canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2RGB)
        else:
            canvas = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        tensor = canvas.astype(np.float32) / 255.0
        return np.transpose(tensor, (2, 0, 1))[None, ...]

    def _parse_outputs(
        self, outputs: list[Any], original_hw: tuple[int, int]
    ) -> tuple[np.ndarray, float, tuple[np.ndarray, ...] | None, tuple[float, ...] | None]:
        """Parse YOLOv8-seg ONNX NMS outputs into a binary segmentation mask.

        Expects an end-to-end ONNX model exported with ``nms=True`` that
        produces two tensors:

        * detections  ``(1, 300, 38)`` — NMS-filtered boxes with mask coefficients
          (columns: x1, y1, x2, y2, score, class, mask_coeff_0…31)
          Box coordinates are in **letterbox** (``self.input_width × self.input_height``) space.
        * prototypes ``(1, 32, 160, 160)`` — per-pixel prototype masks

        The mask assembly replicates Ultralytics' ``process_mask`` +
        ``crop_mask`` + coordinate scaling so the output mask aligns with
        the original frame.

        Returns ``(merged_mask, confidence, instance_masks, instance_confidences)``.
        The *instance_masks* tuple enables dual melt-pool detection so
        downstream code can measure each pool independently.

        Falls back to treating the first output as a raw score-map when the
        model only returns a single tensor (legacy ONNX export).
        """
        if not outputs:
            raise RuntimeError("ONNX model returned no outputs")

        # ── end-to-end NMS format (detections + prototypes) ──────────────
        if len(outputs) >= 2:
            return self._parse_nms_outputs(
                np.asarray(outputs[0]),
                np.asarray(outputs[1]),
                original_hw,
            )

        # ── legacy: raw score-map (non-NMS ONNX export) ──────────────────
        score_map = _extract_score_map(np.asarray(outputs[0]))
        confidence = float(np.max(score_map)) if score_map.size else 0.0
        mask = (score_map >= self.confidence_threshold).astype(np.uint8) * 255
        if mask.shape != original_hw:
            mask = cv2.resize(mask, (original_hw[1], original_hw[0]), interpolation=cv2.INTER_NEAREST)
        return mask.astype(np.uint8), confidence, None, None

    # ------------------------------------------------------------------
    # NMS output helpers
    # ------------------------------------------------------------------

    def _parse_nms_outputs(
        self,
        detections: np.ndarray,
        prototypes: np.ndarray,
        original_hw: tuple[int, int],
    ) -> tuple[np.ndarray, float, tuple[np.ndarray, ...], tuple[float, ...]]:
        """Decode NMS-filtered YOLOv8-seg outputs into per-instance masks.

        Returns ``(merged_mask, max_confidence, instance_masks, instance_confidences)``
        so downstream dual melt-pool logic can measure each pool independently.
        """
        if detections.ndim == 3:
            detections = detections[0]  # (300, 38)
        if prototypes.ndim == 4:
            prototypes = prototypes[0]  # (32, 160, 160)

        scores = detections[:, 4]
        valid = scores > self.confidence_threshold

        if not valid.any():
            empty = np.zeros(original_hw, dtype=np.uint8)
            return empty, 0.0, (), ()

        valid_dets = detections[valid]
        valid_confidences = valid_dets[:, 4].astype(np.float64)
        max_confidence = float(valid_confidences.max())

        # ── compute raw logit masks at prototype resolution ──────────
        mask_coeffs = valid_dets[:, 6:38].astype(np.float32)  # (N, 32)
        proto_flat = prototypes.astype(np.float32).reshape(32, -1)  # (32, 160*160)
        proto_logits = (mask_coeffs @ proto_flat).reshape(-1, 160, 160)  # (N, 160, 160)

        # ── assemble each instance mask ──────────────────────────────
        oh, ow = original_hw
        dw, dh = self._lb_dw, self._lb_dh
        scale = self._lb_scale
        new_w, new_h = self._lb_new_w, self._lb_new_h
        ratio = 160.0 / float(self.input_width)  # proto ↔ input scale

        instance_masks: list[np.ndarray] = []
        instance_confidences: list[float] = []

        for i in range(proto_logits.shape[0]):
            mask_p = proto_logits[i]  # (160, 160)
            bbox_640 = valid_dets[i, :4]  # (x1, y1, x2, y2) in letterbox space

            # --- crop mask to bbox at proto resolution ---
            px1 = max(0, int(bbox_640[0] * ratio))
            py1 = max(0, int(bbox_640[1] * ratio))
            px2 = min(160, int(bbox_640[2] * ratio + 0.5))
            py2 = min(160, int(bbox_640[3] * ratio + 0.5))

            cropped = mask_p[py1:py2, px1:px2]
            if cropped.size == 0:
                instance_masks.append(np.zeros((oh, ow), dtype=np.uint8))
                instance_confidences.append(float(valid_confidences[i]))
                continue

            # --- upsample cropped mask to bbox size (input resolution) ---
            bbox_w = max(1, int(bbox_640[2] - bbox_640[0]))
            bbox_h = max(1, int(bbox_640[3] - bbox_640[1]))
            upsampled = cv2.resize(cropped, (bbox_w, bbox_h), interpolation=cv2.INTER_LINEAR)

            # Threshold at 0 (matches Ultralytics .gt_(0.0))
            binary = (upsampled > 0).astype(np.uint8) * 255

            # --- paste onto full-size letterbox canvas ---
            canvas_640 = np.zeros(
                (self.input_height, self.input_width), dtype=np.uint8
            )
            bx1, by1 = int(bbox_640[0]), int(bbox_640[1])
            canvas_640[by1:by1 + bbox_h, bx1:bx1 + bbox_w] = binary

            # --- remove letterbox padding, scale to original ---
            canvas_cropped = canvas_640[dh:dh + new_h, dw:dw + new_w]
            instance_masks.append(
                cv2.resize(canvas_cropped, (ow, oh), interpolation=cv2.INTER_NEAREST),
            )
            instance_confidences.append(float(valid_confidences[i]))

        # ── merge instances (for single-mask consumers) ─────────────
        merged = (
            np.max(np.stack(instance_masks), axis=0)
            if len(instance_masks) > 1
            else instance_masks[0]
        )
        return (
            merged.astype(np.uint8),
            max_confidence,
            tuple(instance_masks),
            tuple(instance_confidences),
        )


class UltralyticsYoloSegmentor:
    """Segmentation adapter for Ultralytics YOLO models."""

    def __init__(
        self,
        model_path: str | Path,
        model_version: str,
        input_size: int = 640,
        confidence_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        device: str | None = None,
    ) -> None:
        if cv2 is None:
            raise InferenceBackendUnavailable("opencv-python is required for YOLO mask resizing")
        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover - depends on optional package
            raise InferenceBackendUnavailable("ultralytics is not installed") from exc

        model_file = Path(model_path)
        if not model_file.exists():
            raise InferenceBackendUnavailable(f"YOLO model file not found: {model_file}")

        self.model = YOLO(str(model_file))
        self.model_version = model_version
        self.input_size = input_size
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self.device = None if device in {None, "", "auto"} else device

    def predict(self, frame: np.ndarray) -> SegmentationResult:
        start = time.perf_counter()
        results = self.model.predict(
            source=frame,
            imgsz=self.input_size,
            conf=self.confidence_threshold,
            iou=self.iou_threshold,
            device=self.device,
            verbose=False,
        )
        mask, confidence, instance_masks, instance_confidences = _parse_yolo_result(
            results[0] if results else None,
            frame.shape[:2],
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return SegmentationResult(
            mask=mask,
            confidence=confidence,
            inference_ms=elapsed_ms,
            model_version=self.model_version,
            instance_masks=instance_masks,
            instance_confidences=instance_confidences,
        )


class TensorRTSegmentor:
    """TensorRT adapter placeholder with an explicit startup error.

    TensorRT deployment usually needs site-specific CUDA, engine binding and
    memory management code. The class reserves the contract so the rest of the
    system can select the backend from the manifest without changing pipeline
    boundaries.
    """

    def __init__(self, model_path: str | Path, model_version: str) -> None:
        self.model_path = Path(model_path)
        self.model_version = model_version
        raise InferenceBackendUnavailable(
            "TensorRT runtime adapter is reserved; deploy ONNX first or add site-specific TensorRT bindings"
        )


def _extract_score_map(output: np.ndarray) -> np.ndarray:
    array = np.squeeze(output)
    if array.ndim == 3:
        if array.shape[0] <= 4:
            array = array[0]
        elif array.shape[-1] <= 4:
            array = array[..., 0]
        else:
            array = array[0]
    if array.ndim != 2:
        raise RuntimeError(f"unsupported segmentation output shape: {output.shape}")
    if array.dtype.kind in {"u", "i"} and array.max(initial=0) > 1:
        return array.astype(np.float32) / 255.0
    return array.astype(np.float32)


def _parse_yolo_result(
    result: Any,
    original_hw: tuple[int, int],
) -> tuple[np.ndarray, float, tuple[np.ndarray, ...] | None, tuple[float, ...] | None]:
    if result is None or getattr(result, "masks", None) is None:
        return np.zeros(original_hw, dtype=np.uint8), 0.0, None, None

    mask_data = result.masks.data
    if hasattr(mask_data, "cpu"):
        mask_data = mask_data.cpu()
    if hasattr(mask_data, "numpy"):
        mask_data = mask_data.numpy()
    masks = np.asarray(mask_data)
    if masks.size == 0:
        return np.zeros(original_hw, dtype=np.uint8), 0.0, None, None

    confidences = np.ones((masks.shape[0],), dtype=np.float32)
    boxes = getattr(result, "boxes", None)
    if boxes is not None and getattr(boxes, "conf", None) is not None:
        conf = boxes.conf
        if hasattr(conf, "cpu"):
            conf = conf.cpu()
        if hasattr(conf, "numpy"):
            conf = conf.numpy()
        conf_array = np.asarray(conf, dtype=np.float32)
        if conf_array.size:
            confidences = conf_array.reshape(-1)

    instance_masks: list[np.ndarray] = []
    for raw_mask in masks:
        mask = (raw_mask > 0.5).astype(np.uint8) * 255
        if mask.shape != original_hw:
            mask = cv2.resize(mask, (original_hw[1], original_hw[0]), interpolation=cv2.INTER_NEAREST)
        instance_masks.append(mask.astype(np.uint8))

    merged = np.max(np.asarray(instance_masks), axis=0) if instance_masks else np.zeros(original_hw, dtype=np.uint8)
    confidence = float(np.max(confidences)) if confidences.size else 1.0
    return (
        merged.astype(np.uint8),
        confidence,
        tuple(instance_masks),
        tuple(float(v) for v in confidences[: len(instance_masks)]),
    )
