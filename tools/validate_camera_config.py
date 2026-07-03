"""Validate an industrial camera configuration."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.camera.config import validate_camera_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate melt pool camera configuration")
    parser.add_argument("config", help="Path to camera_config.json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = validate_camera_config(args.config)
    if result.config:
        print(f"Camera: {result.config.camera_id}")
        print(f"Driver: {result.config.driver}")
        print(f"Source: {result.config.source}")
        print(f"Resolution: {result.config.width}x{result.config.height}")
        print(f"FPS: {result.config.fps}")

    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for error in result.errors:
        print(f"ERROR: {error}")

    if result.valid:
        print("Camera config validation passed.")
        return 0
    print("Camera config validation failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
