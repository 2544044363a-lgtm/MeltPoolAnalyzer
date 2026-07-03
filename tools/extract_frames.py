"""Extract every Nth frame from videos to build a dataset.

Usage: python tools/extract_frames.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Force UTF-8 on Windows
sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

import cv2

# ── Configuration ──────────────────────────────────────────────────────────
SOURCE_DIR = Path.home() / "Desktop"
SOURCE_FILES = ["test.mp4", "test1.mp4", "test2.mp4", "test3.mp4"]
OUTPUT_DIR = Path("D:/dataset")
FRAME_INTERVAL = 10  # extract 1 frame every N frames
# ───────────────────────────────────────────────────────────────────────────


def extract_frames(
    video_path: Path,
    output_dir: Path,
    interval: int = 10,
) -> int:
    """Extract every *interval*-th frame from *video_path* into *output_dir*.

    Returns the number of frames saved.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"  [FAIL] Cannot open: {video_path}")
        return 0

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    prefix = video_path.stem  # e.g. "test", "test1"
    saved = 0
    frame_idx = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_idx % interval == 0:
            out_name = f"{prefix}_{saved + 1:05d}.jpg"
            out_path = output_dir / out_name
            cv2.imwrite(str(out_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            saved += 1

        frame_idx += 1
        # progress indicator
        if frame_idx % 1000 == 0:
            print(f"    ... {frame_idx}/{total_frames} frames scanned, {saved} saved")

    cap.release()
    print(f"  [OK] {video_path.name}: {saved} frames saved (from {total_frames} total)")
    return saved


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Frame interval: every {FRAME_INTERVAL} frames\n")

    grand_total = 0
    for fname in SOURCE_FILES:
        video_path = SOURCE_DIR / fname
        if not video_path.exists():
            print(f"  [SKIP] File not found: {video_path}")
            continue
        print(f"Processing: {video_path}")
        count = extract_frames(video_path, OUTPUT_DIR, FRAME_INTERVAL)
        grand_total += count

    print(f"\nDone! {grand_total} frames total → {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
