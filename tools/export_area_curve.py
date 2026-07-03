#!/usr/bin/env python3
r"""Export melt pool area vs. real-time curve from a video — matches UI dashboard style.

Usage:
    python tools/export_area_curve.py "D:\dataset\c...\crop_20260701101047-20260701.mp4"
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import matplotlib
import matplotlib.pyplot as plt
import numpy as np

# ── project root ──────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ── UI theme colours (from src/ui/theme.py) ────────────────────────
COLOR_BG       = "#0B0F14"
COLOR_GRID     = "#1F2A3A"
COLOR_AREA     = "#00FF88"    # green  — melt pool area
COLOR_WIDTH    = "#2979FF"    # blue   — width
COLOR_HEIGHT   = "#FFD600"    # yellow — height / length
COLOR_MEAN     = "#FF5252"    # red dashed mean-line
COLOR_SIGMA    = "#FFB74D"    # orange ±1σ band
COLOR_TEXT     = "#B0B8C4"

matplotlib.rcParams.update({
    "figure.facecolor": COLOR_BG,
    "axes.facecolor": COLOR_BG,
    "axes.edgecolor": COLOR_GRID,
    "axes.labelcolor": COLOR_TEXT,
    "text.color": COLOR_TEXT,
    "xtick.color": COLOR_TEXT,
    "ytick.color": COLOR_TEXT,
    "grid.color": COLOR_GRID,
    "grid.alpha": 0.5,
    "legend.facecolor": "#121826",
    "legend.edgecolor": COLOR_GRID,
    "legend.labelcolor": COLOR_TEXT,
    "savefig.facecolor": COLOR_BG,
})


def parse_video_start_time(filename: str) -> datetime:
    """Extract start timestamp from filename like '20260701101047-20260701.mp4'."""
    match = re.search(r"(\d{14})", filename)
    if not match:
        raise ValueError(f"cannot parse timestamp from filename: {filename}")
    return datetime.strptime(match.group(1), "%Y%m%d%H%M%S")


def load_segmentor():
    """Load the YOLO segmentor from project config."""
    from src.inference.model_loader import load_segmentor as loader
    from src.utils.config import load_json

    config = load_json(PROJECT_ROOT / "config" / "model_config.json")

    # Honour use_onnx flag the same way load_pipeline_config() does
    use_onnx = config.get("use_onnx", False)
    if use_onnx:
        model_path = config.get("onnx_path", "models/best.onnx")
        backend = "onnx"
    else:
        model_path = config.get("model_path", "models/best.pt")
        backend = config.get("backend", "yolo")

    if not Path(model_path).is_absolute():
        model_path = str(PROJECT_ROOT / model_path)

    print(f"Model: {model_path}  backend: {backend}")

    seg = loader(
        model_path=model_path,
        backend=backend,
        input_size=tuple(config.get("input_size", [640, 640])),
        confidence_threshold=config.get("confidence_threshold", 0.15),
        iou_threshold=config.get("iou_threshold", 0.45),
        device=config.get("device", "auto"),
    )
    print(f"Segmentor loaded: {type(seg).__name__}  version={seg.model_version}")
    return seg, config


def _plot_scientific(
    t_sec: np.ndarray,
    areas_arr: np.ndarray,
    video_path: Path,
    args: argparse.Namespace,
    timestamps_for_csv: list[datetime],
) -> None:
    """Single-panel scientific paper-style area curve — white bg, smoothed red line."""
    from scipy.interpolate import interp1d
    from scipy.ndimage import uniform_filter1d

    # Interpolate NaN gaps before smoothing (avoids NaN propagation)
    valid_mask = ~np.isnan(areas_arr)
    if valid_mask.sum() < 2:
        print("Warning: too few valid points for scientific plot")
        return

    areas_interp = areas_arr.copy()
    if not valid_mask.all():
        fill = interp1d(
            t_sec[valid_mask], areas_arr[valid_mask],
            kind="linear", bounds_error=False, fill_value="extrapolate",
        )
        areas_interp[~valid_mask] = fill(t_sec[~valid_mask])

    # Smooth
    win = max(1, args.smooth)
    if win % 2 == 0:
        win += 1
    areas_smooth = uniform_filter1d(areas_interp, size=win, mode="nearest")
    areas_smooth = np.clip(areas_smooth, 0, None)

    # Scientific rcParams
    matplotlib.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman"],
        "mathtext.fontset": "stix",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "black",
        "axes.labelcolor": "black",
        "axes.linewidth": 1.0,
        "text.color": "black",
        "xtick.color": "black",
        "ytick.color": "black",
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.major.size": 4,
        "ytick.major.size": 4,
        "xtick.major.width": 1.0,
        "ytick.major.width": 1.0,
        "grid.color": "#CCCCCC",
        "grid.alpha": 0.5,
        "savefig.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(t_sec, areas_smooth, linewidth=1.0, color="#DC143C")

    ax.set_xlabel("Time (s)", fontsize=12)
    ax.set_ylabel("Melt Pool Area (px²)", fontsize=12)
    ax.set_xlim(t_sec[0], t_sec[-1])

    # Spine styling
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(which="both", direction="in", top=False, right=False)

    # Grid
    ax.grid(True, linestyle="--", alpha=0.4, linewidth=0.5)

    plt.tight_layout()

    # Save
    if args.output:
        out_path = Path(args.output)
    else:
        out_path = video_path.with_suffix("_scientific.png")
    fig.savefig(str(out_path), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"\nChart saved: {out_path}")

    # CSV
    csv_path = out_path.with_suffix(".csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("time_s,area_px\n")
        for s_val, a in zip(t_sec, areas_arr):
            a_str = f"{a:.1f}" if not np.isnan(a) else ""
            f.write(f"{s_val:.1f},{a_str}\n")
    print(f"CSV saved: {csv_path}")


def _plot_dashboard(
    t_sec: np.ndarray,
    areas_arr: np.ndarray,
    widths_arr: np.ndarray,
    heights_arr: np.ndarray,
    inf_arr: np.ndarray,
    valid_areas: np.ndarray,
    video_path: Path,
    args: argparse.Namespace,
    timestamps_for_csv: list[datetime],
) -> None:
    """Dark-theme 2-panel dashboard plot matching the UI style."""

    matplotlib.rcParams.update({
        "font.family": "sans-serif",
        "figure.facecolor": COLOR_BG,
        "axes.facecolor": COLOR_BG,
        "axes.edgecolor": COLOR_GRID,
        "axes.labelcolor": COLOR_TEXT,
        "text.color": COLOR_TEXT,
        "xtick.color": COLOR_TEXT,
        "ytick.color": COLOR_TEXT,
        "grid.color": COLOR_GRID,
        "grid.alpha": 0.5,
        "legend.facecolor": "#121826",
        "legend.edgecolor": COLOR_GRID,
        "legend.labelcolor": COLOR_TEXT,
        "savefig.facecolor": COLOR_BG,
    })

    fig, (ax_area, ax_inf) = plt.subplots(
        2, 1, figsize=(16, 7),
        gridspec_kw={"height_ratios": [3, 1]},
    )
    fig.patch.set_facecolor(COLOR_BG)

    # -- Panel 1: Area (primary) + Width & Height (secondary) ---
    ax_area.set_facecolor(COLOR_BG)
    ax_area.set_ylabel("Area / Width / Height  (px / px²)", fontsize=11, color=COLOR_TEXT)
    ax_area.fill_between(t_sec, 0, areas_arr, alpha=0.12, color=COLOR_AREA)
    ax_area.plot(t_sec, areas_arr, linewidth=0.8, color=COLOR_AREA, alpha=0.95, label="Area (px²)")
    ax_area.plot(t_sec, widths_arr, linewidth=0.6, color=COLOR_WIDTH, alpha=0.7,
                 linestyle="--", label="Width (px)")
    ax_area.plot(t_sec, heights_arr, linewidth=0.6, color=COLOR_HEIGHT, alpha=0.7,
                 linestyle="--", label="Height (px)")

    if len(valid_areas) > 1:
        mu = valid_areas.mean()
        sg = valid_areas.std()
        ax_area.axhline(mu, color=COLOR_MEAN, linewidth=1.0, linestyle="--", alpha=0.8)
        ax_area.axhline(mu + sg, color=COLOR_SIGMA, linewidth=0.6, linestyle=":", alpha=0.6)
        ax_area.axhline(mu - sg, color=COLOR_SIGMA, linewidth=0.6, linestyle=":", alpha=0.6)
        ax_area.text(t_sec[-1], mu, f" μ={mu:.0f}", color=COLOR_MEAN, fontsize=8, va="bottom", ha="right")
        ax_area.text(t_sec[-1], mu + sg, f" +1σ", color=COLOR_SIGMA, fontsize=7, va="bottom", ha="right")

    ax_area.legend(loc="upper left", fontsize=8, framealpha=0.8, ncol=3)
    ax_area.grid(True, alpha=0.3, linestyle="dotted")
    ax_area.set_xlim(t_sec[0], t_sec[-1])
    ax_area.set_title(f"Melt Pool Analysis  —  {video_path.stem}",
                      fontsize=13, fontweight="bold", color="#E0E0E0", pad=8)
    ax_area.tick_params(axis="x", labelbottom=False)

    # -- Panel 2: Inference latency ------------------------------
    ax_inf.set_facecolor(COLOR_BG)
    ax_inf.set_xlabel("Time", fontsize=10, color=COLOR_TEXT)
    ax_inf.set_ylabel("Inference (ms)", fontsize=10, color=COLOR_TEXT)
    ax_inf.plot(t_sec, inf_arr, linewidth=0.5, color="#78909C", alpha=0.85)
    ax_inf.fill_between(t_sec, 0, inf_arr, alpha=0.08, color="#78909C")
    ax_inf.axhline(inf_arr.mean(), color=COLOR_MEAN, linewidth=0.8, linestyle="--",
                   alpha=0.7, label=f"μ={inf_arr.mean():.1f}ms")
    ax_inf.legend(loc="upper right", fontsize=8, framealpha=0.8)
    ax_inf.grid(True, alpha=0.3, linestyle="dotted")
    ax_inf.set_xlim(t_sec[0], t_sec[-1])

    n_ticks = 8
    step = max(1, len(timestamps_for_csv) // n_ticks)
    tick_positions = t_sec[::step]
    tick_labels = [timestamps_for_csv[i].strftime("%H:%M:%S") for i in range(0, len(timestamps_for_csv), step)]
    ax_inf.set_xticks(tick_positions)
    ax_inf.set_xticklabels(tick_labels, rotation=15, fontsize=7, color=COLOR_TEXT)

    plt.tight_layout()

    if args.output:
        out_path = Path(args.output)
    else:
        out_path = video_path.with_suffix(".png")
    fig.savefig(str(out_path), dpi=150, bbox_inches="tight", facecolor=COLOR_BG)
    plt.close(fig)
    print(f"\nChart saved: {out_path}")

    # CSV
    csv_path = out_path.with_suffix(".csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("time_s,area_px,width_px,height_px,inference_ms\n")
        for s_val, a, w_val, h_val, inf in zip(t_sec, areas_arr, widths_arr, heights_arr, inf_arr):
            f.write(f"{s_val:.1f},{a:.1f if not np.isnan(a) else ''},"
                    f"{w_val:.1f if not np.isnan(w_val) else ''},"
                    f"{h_val:.1f if not np.isnan(h_val) else ''},"
                    f"{inf:.1f}\n")
    print(f"CSV saved: {csv_path}")


def main():
    parser = argparse.ArgumentParser(description="Export melt pool trend curves (UI-style)")
    parser.add_argument("video", help="Path to video file")
    parser.add_argument("--output", "-o", help="Output PNG path (default: next to video)")
    parser.add_argument("--stride", type=int, default=1, help="Process every N frames (default: 1)")
    parser.add_argument("--max-seconds", type=float, default=0.0,
                        help="Process only the first N seconds (0 = full video)")
    parser.add_argument("--resample", type=float, default=0.0,
                        help="Resample to N-second bins (e.g. --resample 1.0 = 1 value per second, averaged)")
    parser.add_argument("--style", choices=["scientific", "dashboard"], default="scientific",
                        help="Plot style: scientific (default) or dashboard")
    parser.add_argument("--smooth", type=int, default=7, help="Smoothing window size (odd, default 7)")
    args = parser.parse_args()

    video_path = Path(args.video)
    if not video_path.exists():
        print(f"Error: video not found: {video_path}")
        sys.exit(1)

    # ── Load model ────────────────────────────────────────────────
    print("Loading model...")
    segmentor, config = load_segmentor()

    # ── Open video ────────────────────────────────────────────────
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video_start = parse_video_start_time(video_path.name)
    n_processed = total_frames // args.stride
    max_frames = int(args.max_seconds * fps) if args.max_seconds > 0 else total_frames
    n_processed = min(n_processed, max_frames // args.stride) if args.max_seconds > 0 else n_processed

    print(f"Video: {width}x{height}  {fps:.1f}fps  {total_frames}frames  stride={args.stride}→{n_processed}")
    if args.max_seconds > 0:
        print(f"Time limit: {args.max_seconds:.1f}s → {max_frames} frames")
    print(f"Start: {video_start.strftime('%Y-%m-%d %H:%M:%S')}")

    # ── Measure geometry ──────────────────────────────────────────
    from src.measurement.geometry import measure_pool

    min_mask_area = config.get("min_mask_area", 20)

    timestamps: list[datetime] = []
    areas: list[float] = []
    widths: list[float] = []
    heights_list: list[float] = []
    confidences: list[float] = []
    inference_ms: list[float] = []
    frame_nums: list[int] = []

    print("\nProcessing frames...")
    t_start = time.perf_counter()
    processed = 0

    for i in range(total_frames):
        ret, frame = cap.read()
        if not ret:
            break
        if i % args.stride != 0:
            continue
        if max_frames > 0 and i >= max_frames:
            break

        try:
            result = segmentor.predict(frame)

            # Compute melt pool geometry from mask
            area_px = float(np.count_nonzero(result.mask))
            if area_px < min_mask_area:
                # No meaningful melt pool in this frame
                timestamps.append(video_start + timedelta(seconds=i / fps))
                areas.append(np.nan)
                widths.append(np.nan)
                heights_list.append(np.nan)
                confidences.append(result.confidence)
                inference_ms.append(result.inference_ms)
                frame_nums.append(i)
                processed += 1
                continue

            try:
                from src.measurement.geometry import measure_pool
                geo = measure_pool(result.mask)
                w_val = geo.width_px
                h_val = geo.height_px
            except (ValueError, Exception):
                w_val = np.nan
                h_val = np.nan

            timestamps.append(video_start + timedelta(seconds=i / fps))
            areas.append(area_px)
            widths.append(w_val)
            heights_list.append(h_val)
            confidences.append(result.confidence)
            inference_ms.append(result.inference_ms)
            frame_nums.append(i)
            processed += 1

            if processed % 200 == 0:
                elapsed = time.perf_counter() - t_start
                rate = processed / elapsed
                remaining = (n_processed - processed) / rate if rate > 0 else 0
                print(f"  {processed}/{n_processed}  ({processed/n_processed*100:.0f}%)  "
                      f"{rate:.1f} fps  ETA {remaining:.0f}s")

        except Exception as exc:
            print(f"  WARN frame {i}: {exc}")
            continue

    cap.release()
    elapsed = time.perf_counter() - t_start
    print(f"Done: {processed} frames in {elapsed:.0f}s  ({processed/elapsed:.1f} fps avg)")

    if not areas:
        print("Error: no valid frames")
        sys.exit(1)

    areas_arr = np.array(areas)
    widths_arr = np.array(widths)
    heights_arr = np.array(heights_list)
    inf_arr = np.array(inference_ms)

    # ── Statistics ─────────────────────────────────────────────────
    valid = ~np.isnan(areas_arr)
    valid_areas = areas_arr[valid]

    print(f"\n{'─'*40}")
    print(f"Valid frames: {valid.sum()}/{len(areas_arr)} ({valid.sum()/len(areas_arr)*100:.1f}%)")
    if len(valid_areas):
        print(f"Area  px² : {valid_areas.min():.0f} ~ {valid_areas.max():.0f}  "
              f"μ={valid_areas.mean():.1f}  σ={valid_areas.std():.1f}")
    valid_w = widths_arr[valid]
    valid_h = heights_arr[valid]
    if len(valid_w):
        print(f"Width px  : {np.nanmin(valid_w):.1f} ~ {np.nanmax(valid_w):.1f}  "
              f"μ={np.nanmean(valid_w):.1f}")
        print(f"Height px : {np.nanmin(valid_h):.1f} ~ {np.nanmax(valid_h):.1f}  "
              f"μ={np.nanmean(valid_h):.1f}")
    print(f"Inference  : μ={inf_arr.mean():.1f}ms  σ={inf_arr.std():.1f}ms")
    print(f"Confidence : μ={np.mean(confidences):.3f}")

    # ── Resample to N-second bins ──────────────────────────────────
    if args.resample > 0:
        t0 = timestamps[0] if timestamps else video_start
        t_arr = np.array([(t - t0).total_seconds() for t in timestamps])
        bin_edges = np.arange(t_arr[0], t_arr[-1] + args.resample, args.resample)
        bin_centers = bin_edges[:-1] + args.resample / 2.0
        bin_indices = np.digitize(t_arr, bin_edges) - 1

        def _bin_mean(values: np.ndarray) -> np.ndarray:
            """Average values within each bin; NaN bins become NaN."""
            binned = np.full(len(bin_centers), np.nan)
            for bi in range(len(bin_centers)):
                mask = bin_indices == bi
                if mask.any():
                    chunk = values[mask]
                    valid = chunk[~np.isnan(chunk)]
                    binned[bi] = float(valid.mean()) if len(valid) > 0 else np.nan
            return binned

        def _bin_count(values: np.ndarray) -> np.ndarray:
            """Count non-NaN frames per bin."""
            counts = np.zeros(len(bin_centers), dtype=int)
            for bi in range(len(bin_centers)):
                mask = bin_indices == bi
                counts[bi] = mask.sum()
            return counts

        t_resampled = bin_centers
        frame_counts = _bin_count(areas_arr)
        areas_arr = _bin_mean(areas_arr)
        widths_arr = _bin_mean(widths_arr)
        heights_arr = _bin_mean(heights_arr)
        inf_arr = _bin_mean(inf_arr)

        # Rebuild timestamps for CSV
        timestamps_resampled = [t0 + timedelta(seconds=float(s)) for s in bin_centers]

        print(f"\nResampled: {len(bin_edges)-1} bins × {args.resample:.1f}s   "
              f"{frame_counts.sum()} frames total   "
              f"μ={frame_counts[frame_counts>0].mean():.1f} frames/bin")
    else:
        t_resampled = None
        timestamps_resampled = timestamps
        frame_counts = None

    # ═══════════════════════════════════════════════════════════════
    # Plot
    # ═══════════════════════════════════════════════════════════════

    # Convert timestamps to seconds-from-start for plotting
    if args.resample > 0:
        t_sec = t_resampled
    else:
        t0_plot = timestamps[0] if timestamps else video_start
        t_sec = np.array([(t - t0_plot).total_seconds() for t in timestamps])

    if args.style == "scientific":
        _plot_scientific(
            t_sec, areas_arr, video_path, args,
            timestamps_resampled if args.resample > 0 else timestamps,
        )
    else:
        _plot_dashboard(
            t_sec, areas_arr, widths_arr, heights_arr, inf_arr,
            valid_areas, video_path, args,
            timestamps_resampled if args.resample > 0 else timestamps,
        )


if __name__ == "__main__":
    main()
