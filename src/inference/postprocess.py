"""Mask post-processing helpers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.inference.segmentor import SegmentationResult


@dataclass(frozen=True)
class CandidateMask:
    mask: np.ndarray
    confidence: float
    area_px: float


def largest_component(mask: np.ndarray) -> np.ndarray:
    """Return a binary mask containing the largest connected component."""

    try:
        import cv2
    except ImportError:
        return (mask > 0).astype(np.uint8) * 255

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), connectivity=8)
    if num_labels <= 1:
        return (mask > 0).astype(np.uint8) * 255
    largest_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (labels == largest_label).astype(np.uint8) * 255


def select_top_confident_instances(
    segmentation: SegmentationResult,
    max_instances: int = 2,
    min_area_px: float = 1.0,
) -> tuple[CandidateMask, ...]:
    """Return top mask instances sorted by confidence, then area.

    Single-mask backends are represented as one instance after legacy largest
    component cleanup. Multi-instance backends keep instance confidence
    aligned with each mask.
    """

    candidates: list[CandidateMask] = []
    if segmentation.instance_masks is not None:
        confidences = segmentation.instance_confidences or ()
        for index, raw_mask in enumerate(segmentation.instance_masks):
            mask = (raw_mask > 0).astype(np.uint8) * 255
            area_px = float(np.count_nonzero(mask))
            if area_px < min_area_px:
                continue
            confidence = float(confidences[index]) if index < len(confidences) else float(segmentation.confidence)
            candidates.append(CandidateMask(mask=mask, confidence=confidence, area_px=area_px))
    else:
        mask = largest_component(segmentation.mask)
        area_px = float(np.count_nonzero(mask))
        if area_px >= min_area_px:
            candidates.append(CandidateMask(mask=mask, confidence=float(segmentation.confidence), area_px=area_px))

    candidates.sort(key=lambda item: (item.confidence, item.area_px), reverse=True)
    return tuple(candidates[:max(0, max_instances)])
