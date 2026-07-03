from __future__ import annotations

import numpy as np
import pytest

from src.camera.image_folder_source import ImageFolderSource

cv2 = pytest.importorskip("cv2")


def test_image_folder_source_reads_sorted_images_as_camera_frames(tmp_path):
    first = np.full((16, 20, 3), 40, dtype=np.uint8)
    second = np.full((16, 20, 3), 120, dtype=np.uint8)
    cv2.imwrite(str(tmp_path / "b_frame.png"), second)
    cv2.imwrite(str(tmp_path / "a_frame.png"), first)
    source = ImageFolderSource(tmp_path)

    source.open()
    frame_1 = source.grab_frame()
    frame_2 = source.grab_frame()

    assert frame_1.frame_number == 1
    assert frame_2.frame_number == 2
    assert int(frame_1.image[0, 0, 0]) == 40
    assert int(frame_2.image[0, 0, 0]) == 120
    with pytest.raises(EOFError):
        source.grab_frame()


def test_image_folder_source_reads_single_image(tmp_path):
    image_path = tmp_path / "single.png"
    cv2.imwrite(str(image_path), np.full((12, 12, 3), 200, dtype=np.uint8))
    source = ImageFolderSource(image_path)

    source.open()
    frame = source.grab_frame()

    assert frame.frame_number == 1
    assert frame.image.shape == (12, 12, 3)
