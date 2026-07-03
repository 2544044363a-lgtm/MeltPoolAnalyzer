"""Validate an industrial model manifest."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.inference.model_manifest import validate_model_manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate melt pool model manifest")
    parser.add_argument("manifest", help="Path to model manifest JSON")
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail if model files referenced by the manifest are missing",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = validate_model_manifest(args.manifest, require_files=args.require_files)
    if result.manifest:
        print(f"Model: {result.manifest.model_id}")
        print(f"Version: {result.manifest.model_version}")
        print(f"Backend: {result.manifest.backend}")
        print(f"Task: {result.manifest.task}")

    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for error in result.errors:
        print(f"ERROR: {error}")

    if result.valid:
        print("Model manifest validation passed.")
        return 0
    print("Model manifest validation failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
