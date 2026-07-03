"""Entry point for the Industrial Melt Pool Analyzer."""

from __future__ import annotations

import sys

# Force UTF-8 output on Windows so the industrial console (rich) renders
# box-drawing glyphs, and CJK text correctly.
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

import argparse
from pathlib import Path

from src.data.database import Database
from src.data.logger_setup import setup_logging
from src.version import __version__


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Industrial Melt Pool Analyzer")
    parser.add_argument("--source", help="Video file/camera index for offline debugging")
    parser.add_argument("--no-ui", action="store_true", help="Start without PyQt UI")
    parser.add_argument("--realtime", action="store_true", help="Run source through realtime capture/worker queues")
    parser.add_argument("--limit", type=int, help="Maximum frames to process in offline mode")
    parser.add_argument("--save-overlays", action="store_true", help="Save annotated frame overlays in offline mode")
    parser.add_argument("--export-video", help="Export offline detection overlay video to this MP4 path")
    parser.add_argument("--export-csv", help="Export inspection records to this CSV path after initialization/processing")
    parser.add_argument("--diagnostics", action="store_true", help="Create a diagnostic bundle after initialization/processing")
    parser.add_argument(
        "--db",
        default="output/database/meltpool.db",
        help="SQLite database path",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logger = setup_logging()
    logger.info("Starting Melt Pool Analyzer v%s", __version__)

    db = Database(Path(args.db))
    db.initialize()

    if args.no_ui:
        if args.source:
            from src.ui.console import IndustrialConsole, FrameReport

            con = IndustrialConsole()
            con.print_header(version=__version__, source=args.source)

            # Collect the last frame result for detailed display
            _last_result: list[FrameReport] = []

            def _on_frame(result: Any) -> None:
                """Callback: capture FrameProcessResult → FrameReport."""
                geo = result.geometry
                rec = result.record
                extra = rec.extra or {}
                stability = 1.0 - float(extra.get("stability_cv", 0.0))
                stability = max(0.0, min(1.0, stability))
                _last_result.clear()
                _last_result.append(FrameReport(
                    frame_number=rec.frame_number,
                    area_px=geo.area_px,
                    width_px=geo.width_px,
                    height_px=geo.height_px,
                    confidence=rec.confidence,
                    stability=stability,
                    deviation_px=rec.deviation.deviation_px if rec.deviation else 0.0,
                    latency_ms=float(extra.get("inference_ms", 0.0)),
                    status=rec.status.value,
                    anomaly_codes=list(rec.anomaly_codes) if rec.anomaly_codes else [],
                ))

            import time
            t_start = time.perf_counter()

            if args.realtime:
                from src.pipeline.realtime import run_realtime_source

                summary = run_realtime_source(
                    source=args.source,
                    database=db,
                    limit=args.limit,
                    save_overlays=args.save_overlays,
                    timeout=10,
                )
            else:
                from src.pipeline.offline import run_source

                summary = run_source(
                    source=args.source,
                    database=db,
                    limit=args.limit,
                    save_overlays=args.save_overlays,
                    export_video=args.export_video,
                    on_frame=_on_frame,
                )

            elapsed_ms = (time.perf_counter() - t_start) * 1000.0

            # Display single-frame detail if available
            if _last_result:
                con.print_single_frame(_last_result[0], args.source)

            con.print_batch_summary(
                source=summary.source,
                processed=getattr(summary, "processed_frames", getattr(summary, "captured_frames", 0)),
                saved=getattr(summary, "saved_records", 0),
                status_counts=dict(summary.status_counts),
                db_path=str(getattr(summary, "database_path", Path(args.db)).resolve()
                           if hasattr(summary, "database_path") else Path(args.db).resolve()),
                summary_path=str(summary.summary_path.resolve()) if getattr(summary, "summary_path", None) else None,
                overlay_dir=str(summary.overlay_dir.resolve()) if getattr(summary, "overlay_dir", None) else None,
                elapsed_ms=elapsed_ms,
            )
            if getattr(summary, "video_path", None):
                print(f"Detection video: {summary.video_path.resolve()}")
            con.print_footer()
            _run_optional_exports(args, db)
            return 0

        from src.ui.console import IndustrialConsole, PALETTE as CP
        con = IndustrialConsole()
        con.print_header(version=__version__, source=None)
        con.rule("SYSTEM INITIALIZED")
        from rich.box import ROUNDED
        from rich.panel import Panel
        con.rich.print(Panel(
            f"[{CP['muted']}]Database:[/{CP['muted']}] {Path(args.db).resolve()}\n"
            f"[{CP['muted']}]Status:[/{CP['muted']}]   [{CP['muted']}]IDLE — no source provided[/{CP['muted']}]",
            border_style=CP["border"],
            box=ROUNDED,
            title="SYSTEM STATUS",
            title_align="left",
        ))
        con.print_footer("IDLE")
        _run_optional_exports(args, db)
        return 0

    try:
        from src.ui.main_window import run_app
    except ImportError as exc:
        logger.warning("PyQt6 UI unavailable: %s", exc)
        print("PyQt6 UI is not available. Run with --no-ui for CLI initialization.")
        return 2

    return run_app(version=__version__, source=args.source, database_path=args.db)


def _run_optional_exports(args: argparse.Namespace, db: Database) -> None:
    if args.export_csv:
        from src.data.export import export_records_to_csv

        export_records_to_csv(db.path, args.export_csv)
        print(f"CSV export: {Path(args.export_csv).resolve()}")

    if args.diagnostics:
        from src.utils.diagnostics import create_diagnostic_bundle

        bundle = create_diagnostic_bundle()
        print(f"Diagnostic bundle: {bundle.resolve()}")


if __name__ == "__main__":
    raise SystemExit(main())
