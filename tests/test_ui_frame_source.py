from __future__ import annotations

import numpy as np
import pytest

from src.ui.live_view import FrameSource

cv2 = pytest.importorskip("cv2")


def test_preview_frame_does_not_consume_single_image(tmp_path):
    image_path = tmp_path / "single.png"
    cv2.imwrite(str(image_path), np.full((8, 8, 3), 127, dtype=np.uint8))

    source = FrameSource(str(image_path))
    try:
        preview = source.preview_frame()
        first = source.next_frame()
        ended = source.next_frame()
    finally:
        source.close()

    assert preview is not None
    assert preview.frame_number == 1
    assert first is not None
    assert first.frame_number == 1
    assert ended is None


def test_preview_frame_does_not_advance_image_folder(tmp_path):
    for index in range(2):
        cv2.imwrite(str(tmp_path / f"frame_{index}.png"), np.full((8, 8, 3), index, dtype=np.uint8))

    source = FrameSource(str(tmp_path))
    try:
        preview = source.preview_frame()
        first = source.next_frame()
        second = source.next_frame()
    finally:
        source.close()

    assert preview is not None
    assert preview.frame_number == 1
    assert first is not None
    assert first.frame_number == 1
    assert second is not None
    assert second.frame_number == 2
