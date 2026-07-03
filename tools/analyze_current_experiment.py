"""Run an offline current-state melt-pool comparison experiment."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.current_experiment import ExperimentConfigError, run_current_experiment


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze normal/current-up/current-down melt-pool videos")
    parser.add_argument("config", help="Path to current experiment JSON config")
    parser.add_argument("--output", help="Output directory. Defaults to output/experiments/<experiment_id>")
    parser.add_argument("--limit-frames", type=int, help="Maximum frames to process per source")
    parser.add_argument("--no-figures", action="store_true", help="Skip PNG figure generation")
    parser.add_argument("--no-report", action="store_true", help="Skip Markdown report generation")
    parser.add_argument("--no-pool-features", action="store_true", help="Skip pool_features.csv export")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        result = run_current_experiment(
            config_path=args.config,
            output_dir=args.output,
            limit_frames=args.limit_frames,
            generate_figures=not args.no_figures,
            generate_report=not args.no_report,
            generate_pool_features=not args.no_pool_features,
        )
    except ExperimentConfigError as exc:
        print(f"ERROR: {exc}")
        return 2

    print(f"Experiment: {result.experiment_id}")
    print(f"Output: {result.output_dir.resolve()}")
    print(f"Processed sources: {result.processed_sources}")
    print(f"Processed frames: {result.processed_frames}")
    print(f"Frame features: {result.frame_features_path.resolve()}")
    print(f"Video summary: {result.video_summary_path.resolve()}")
    print(f"State summary: {result.state_summary_path.resolve()}")

    if result.pool_features_path:
        print(f"Pool features: {result.pool_features_path.resolve()}")
    if result.report_path:
        print(f"Report: {result.report_path.resolve()}")
    if result.errors_path:
        print(f"Errors: {result.errors_path.resolve()} ({len(result.errors)} errors)")
    if result.metadata_path:
        print(f"Metadata: {result.metadata_path.resolve()}")

    if result.figures_skipped_reason:
        print(f"Figures skipped: {result.figures_skipped_reason}")
    elif result.figures_dir is not None:
        print(f"Figures: {result.figures_dir.resolve()} ({len(result.figure_paths)} files)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
