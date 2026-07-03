"""Validate an industrial calibration manifest."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.preprocessing.calibration_manifest import validate_calibration_manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate melt pool calibration manifest")
    parser.add_argument("calibration", help="Path to calibration JSON")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = validate_calibration_manifest(args.calibration)
    if result.manifest:
        print(f"Calibration: {result.manifest.calibration_version}")
        print(f"Camera: {result.manifest.camera_id or 'unset'}")
        print(f"Line: {result.manifest.weld_line.line_version}")
        print(f"Metric enabled: {result.manifest.pixel_size_mm is not None and result.manifest.pixel_size_mm > 0}")

    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for error in result.errors:
        print(f"ERROR: {error}")

    if result.valid:
        print("Calibration validation passed.")
        return 0
    print("Calibration validation failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
