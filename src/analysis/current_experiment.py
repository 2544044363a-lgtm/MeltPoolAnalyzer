"""Offline comparison tool for current-state melt-pool experiments.

Phases implemented:
  - Phase 1 (MVP): config loading, batch processing, CSV export, CLI tool, tests
  - Phase 2: time curves, boxplots, scatter plots
  - Phase 3: Markdown report with auto-generated statistical conclusions
  - Phase 4: stable interval clipping, sample-FPS downsampling, frame limit
  - Phase 5: multi-pool features (pool_features.csv), brightness metrics
  - Phase 6: discrimination rules based on normal-state baseline
  - Phase 7: run_metadata.json, errors.csv, reproducible command recording
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

from src.data.database import Database
from src.pipeline.offline import FrameProcessResult, run_source

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]

# ═══════════════════════════════════════════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════════════════════════════════════════

REQUIRED_STATES = ("normal", "current_up", "current_down")
SOURCE_SUFFIXES = {".mp4", ".avi", ".mkv", ".mov", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mkv", ".mov"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}

FRAME_FEATURE_FIELDS = [
    "experiment_id",
    "state",
    "state_label",
    "video_id",
    "source_path",
    "frame_number",
    "time_s",
    "status",
    "confidence",
    "area_px",
    "width_px",
    "height_px",
    "aspect_ratio",
    "center_x",
    "center_y",
    "deviation_px",
    "deviation_mm",
    "deviation_direction",
    "anomaly_codes",
    "overexposed_ratio",
    "stability_status",
    "pool_count",
    "area_mm2",
    "width_mm",
    "height_mm",
    "perimeter_px",
    "circularity",
    "angle_deg",
    "no_detection_flag",
]

POOL_FEATURE_FIELDS = [
    "experiment_id",
    "state",
    "state_label",
    "video_id",
    "frame_number",
    "time_s",
    "pool_id",
    "area_px",
    "area_mm2",
    "width_px",
    "height_px",
    "aspect_ratio",
    "center_x",
    "center_y",
    "confidence",
    "status",
    "centroid_offset_px",
    "centroid_offset_mm",
    "left_right_area_diff_px2",
    "left_right_area_diff_mm2",
    "area_sliding_variance",
    "area_fluctuation_percent",
]

SUMMARY_FIELDS = [
    "experiment_id",
    "state",
    "state_label",
    "video_count",
    "frame_count",
    "processed_frames",
    "good_frames",
    "warning_frames",
    "ng_frames",
    "error_frames",
    "good_ratio",
    "warning_ratio",
    "ng_ratio",
    "error_ratio",
    "area_mean",
    "area_std",
    "area_cv",
    "width_mean",
    "width_std",
    "height_mean",
    "height_std",
    "aspect_ratio_mean",
    "deviation_abs_mean",
    "deviation_abs_std",
    "overexposed_mean",
    "pool_count_mean",
    "perimeter_mean",
    "circularity_mean",
]

ERROR_FIELDS = [
    "experiment_id",
    "state",
    "video_id",
    "source_path",
    "error_type",
    "error_message",
]

# ═══════════════════════════════════════════════════════════════════════════════
# Data Classes
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass(frozen=True)
class StateConfig:
    state: str
    label: str
    source_dir: Path


@dataclass(frozen=True)
class ExperimentConfig:
    experiment_id: str
    states: dict[str, StateConfig]
    analysis: dict[str, Any]


@dataclass(frozen=True)
class SourceSpec:
    state: str
    label: str
    path: Path

    @property
    def video_id(self) -> str:
        return self.path.stem


@dataclass(frozen=True)
class ExperimentRunResult:
    experiment_id: str
    output_dir: Path
    frame_features_path: Path
    video_summary_path: Path
    state_summary_path: Path
    figures_dir: Path | None
    figure_paths: tuple[Path, ...]
    figures_skipped_reason: str | None
    report_path: Path | None
    pool_features_path: Path | None
    errors_path: Path | None
    metadata_path: Path | None
    processed_sources: int
    processed_frames: int
    errors: list[dict[str, Any]] = field(default_factory=list)


class ExperimentConfigError(ValueError):
    """Raised when an experiment config is incomplete or invalid."""


# ═══════════════════════════════════════════════════════════════════════════════
# Config Loading & Validation
# ═══════════════════════════════════════════════════════════════════════════════


def load_experiment_config(path: str | Path) -> ExperimentConfig:
    config_path = Path(path)
    data = json.loads(config_path.read_text(encoding="utf-8"))
    return validate_experiment_config(data, base_dir=Path.cwd())


def validate_experiment_config(data: dict[str, Any], base_dir: str | Path = ".") -> ExperimentConfig:
    experiment_id = str(data.get("experiment_id", "")).strip()
    if not experiment_id:
        raise ExperimentConfigError("experiment_id is required")

    raw_states = data.get("states")
    if not isinstance(raw_states, dict):
        raise ExperimentConfigError("states must be an object")

    states: dict[str, StateConfig] = {}
    root = Path(base_dir)
    for state in REQUIRED_STATES:
        raw_state = raw_states.get(state)
        if not isinstance(raw_state, dict):
            raise ExperimentConfigError(f"states.{state} is required")
        source_dir_value = raw_state.get("source_dir")
        if not source_dir_value:
            raise ExperimentConfigError(f"states.{state}.source_dir is required")
        source_dir = Path(str(source_dir_value))
        if not source_dir.is_absolute():
            source_dir = (root / source_dir).resolve()
        if not source_dir.exists():
            raise ExperimentConfigError(f"source_dir does not exist for {state}: {source_dir}")

        states[state] = StateConfig(
            state=state,
            label=str(raw_state.get("label", state)),
            source_dir=source_dir,
        )

    analysis = data.get("analysis", {})
    if analysis is None:
        analysis = {}
    if not isinstance(analysis, dict):
        raise ExperimentConfigError("analysis must be an object")

    return ExperimentConfig(experiment_id=experiment_id, states=states, analysis=analysis)


def iter_state_sources(config: ExperimentConfig) -> list[SourceSpec]:
    sources: list[SourceSpec] = []
    for state in REQUIRED_STATES:
        state_config = config.states[state]
        if state_config.source_dir.is_file():
            candidate_paths = [state_config.source_dir]
        else:
            candidate_paths = sorted(
                path
                for path in state_config.source_dir.iterdir()
                if path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES
            )
        if not candidate_paths:
            raise ExperimentConfigError(f"no supported source files found for {state}: {state_config.source_dir}")
        for path in candidate_paths:
            sources.append(
                SourceSpec(
                    state=state,
                    label=state_config.label,
                    path=path,
                )
            )
    return sources


# ═══════════════════════════════════════════════════════════════════════════════
# Main Experiment Runner
# ═══════════════════════════════════════════════════════════════════════════════


def run_current_experiment(
    config_path: str | Path,
    output_dir: str | Path | None = None,
    limit_frames: int | None = None,
    generate_figures: bool = True,
    generate_report: bool = True,
    generate_pool_features: bool = True,
) -> ExperimentRunResult:
    """Run a full current-state comparison experiment.

    Args:
        config_path: Path to the experiment JSON config file.
        output_dir: Output directory override. Defaults to ``output/experiments/<experiment_id>/``.
        limit_frames: Maximum frames per source (for quick debugging).
        generate_figures: Whether to produce PNG comparison figures.
        generate_report: Whether to produce ``report.md``.
        generate_pool_features: Whether to export per-pool ``pool_features.csv``.
    """
    config = load_experiment_config(config_path)
    sources = iter_state_sources(config)
    output = Path(output_dir) if output_dir is not None else Path("output") / "experiments" / config.experiment_id
    output.mkdir(parents=True, exist_ok=True)

    # Phase 4: read analysis parameters
    analysis = config.analysis
    stable_start_s = _optional_float(analysis.get("stable_start_s"))
    stable_end_s = _optional_float(analysis.get("stable_end_s"))
    sample_fps = _optional_float(analysis.get("sample_fps"))
    window_size_frames = int(analysis.get("window_size_frames", 30))

    db = Database(output / "experiment.db")
    db.initialize()

    frame_rows: list[dict[str, Any]] = []
    pool_rows: list[dict[str, Any]] = []
    video_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for source in sources:
        source_rows: list[dict[str, Any]] = []
        source_pool_rows: list[dict[str, Any]] = []
        source_error: dict[str, Any] | None = None
        fps = _source_fps(source.path)

        # Phase 4: calculate effective sampling rate
        effective_sample_every_n = 1
        if sample_fps and sample_fps > 0 and fps > 0:
            effective_sample_every_n = max(1, round(fps / sample_fps))

        try:
            frame_counter = [0]  # mutable counter for closure

            def _capture(result: FrameProcessResult) -> None:
                frame_counter[0] += 1

                # Phase 4: sample-FPS downsampling
                if effective_sample_every_n > 1 and frame_counter[0] % effective_sample_every_n != 0:
                    return

                # Phase 4: stable interval clipping
                frame_idx = frame_counter[0] - 1  # 0-based
                time_s = (frame_idx) / fps if fps > 0 else 0.0
                if stable_start_s is not None and time_s < stable_start_s:
                    return
                if stable_end_s is not None and time_s > stable_end_s:
                    return

                row = _frame_result_to_row(config.experiment_id, source, result, fps)
                source_rows.append(row)

                # Phase 5: pool-level features
                if generate_pool_features and result.pool_instances:
                    for pool in result.pool_instances:
                        source_pool_rows.append(
                            _pool_to_row(config.experiment_id, source, result, pool, fps)
                        )

            summary = run_source(
                source=str(source.path),
                database=db,
                limit=limit_frames,
                summary_dir=output / "source_summaries",
                on_frame=_capture,
                persist_records=False,
            )
        except Exception as exc:
            source_error = {
                "experiment_id": config.experiment_id,
                "state": source.state,
                "video_id": source.video_id,
                "source_path": str(source.path),
                "error_type": type(exc).__name__,
                "error_message": str(exc),
            }
            errors.append(source_error)
            # Create empty summary for failed source so video/state summaries are still complete
            summary = None

        frame_rows.extend(source_rows)
        pool_rows.extend(source_pool_rows)
        video_rows.append(
            _summary_row(
                config.experiment_id,
                source,
                source_rows,
                processed_frames=summary.processed_frames if summary else 0,
                video_count=1,
                window_size_frames=window_size_frames,
            )
        )

    # Phase 4: apply frame limit post-sampling
    if limit_frames is not None and limit_frames > 0:
        frame_rows = _limit_rows_per_source(frame_rows, limit_frames)

    # Build state-level summaries
    state_rows = [
        _summary_row(
            config.experiment_id,
            SourceSpec(
                state=state,
                label=config.states[state].label,
                path=config.states[state].source_dir,
            ),
            [row for row in frame_rows if row["state"] == state],
            processed_frames=sum(int(row["processed_frames"]) for row in video_rows if row["state"] == state),
            video_count=sum(1 for row in video_rows if row["state"] == state),
            window_size_frames=window_size_frames,
        )
        for state in REQUIRED_STATES
    ]

    # Write CSVs
    frame_features_path = output / "frame_features.csv"
    video_summary_path = output / "video_summary.csv"
    state_summary_path = output / "state_summary.csv"

    _write_csv(frame_features_path, FRAME_FEATURE_FIELDS, frame_rows)
    _write_csv(video_summary_path, SUMMARY_FIELDS, video_rows)
    _write_csv(state_summary_path, SUMMARY_FIELDS, state_rows)

    # Phase 5: pool_features.csv
    pool_features_path: Path | None = None
    if generate_pool_features and pool_rows:
        pool_features_path = output / "pool_features.csv"
        _write_csv(pool_features_path, POOL_FEATURE_FIELDS, pool_rows)

    # Phase 7: errors.csv
    errors_path: Path | None = None
    if errors:
        errors_path = output / "errors.csv"
        _write_csv(errors_path, ERROR_FIELDS, errors)

    # Phase 2: figures
    figure_paths: tuple[Path, ...] = ()
    figures_dir: Path | None = None
    figures_skipped_reason: str | None = None
    if generate_figures:
        figures_dir = output / "figures"
        figure_paths, figures_skipped_reason = generate_experiment_figures(frame_rows, video_rows, figures_dir)

    # Phase 7: run metadata
    metadata_path = _write_run_metadata(output, config, sources, len(frame_rows), errors)

    # Phase 3: report
    report_path: Path | None = None
    if generate_report:
        report_path = _generate_markdown_report(
            output=output,
            config=config,
            frame_rows=frame_rows,
            video_rows=video_rows,
            state_rows=state_rows,
            figures_dir=figures_dir,
            figure_paths=figure_paths,
            figures_skipped_reason=figures_skipped_reason,
            errors=errors,
            config_path=config_path,
            sample_fps=sample_fps,
            stable_start_s=stable_start_s,
            stable_end_s=stable_end_s,
            limit_frames=limit_frames,
        )

    return ExperimentRunResult(
        experiment_id=config.experiment_id,
        output_dir=output,
        frame_features_path=frame_features_path,
        video_summary_path=video_summary_path,
        state_summary_path=state_summary_path,
        figures_dir=figures_dir,
        figure_paths=figure_paths,
        figures_skipped_reason=figures_skipped_reason,
        report_path=report_path,
        pool_features_path=pool_features_path,
        errors_path=errors_path,
        metadata_path=metadata_path,
        processed_sources=len(sources),
        processed_frames=len(frame_rows),
        errors=errors,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 3: Markdown Report
# ═══════════════════════════════════════════════════════════════════════════════


def _generate_markdown_report(
    output: Path,
    config: ExperimentConfig,
    frame_rows: list[dict[str, Any]],
    video_rows: list[dict[str, Any]],
    state_rows: list[dict[str, Any]],
    figures_dir: Path | None,
    figure_paths: tuple[Path, ...],
    figures_skipped_reason: str | None,
    errors: list[dict[str, Any]],
    config_path: str | Path,
    sample_fps: float | None,
    stable_start_s: float | None,
    stable_end_s: float | None,
    limit_frames: int | None,
) -> Path:
    path = output / "report.md"
    sections: list[str] = []

    # Header
    sections.append(f"# 电流状态熔池对比分析报告")
    sections.append(f"")
    sections.append(f"**实验ID:** `{config.experiment_id}`")
    sections.append(f"**生成时间:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    sections.append(f"")

    # ── 1. Experiment Info ──
    sections.append(f"## 1. 实验信息")
    sections.append(f"")
    sections.append(f"| 状态 | 标签 | 输入目录 |")
    sections.append(f"|------|------|----------|")
    for state in REQUIRED_STATES:
        sc = config.states[state]
        sections.append(f"| `{state}` | {sc.label} | `{sc.source_dir}` |")
    sections.append(f"")

    # Analysis parameters
    sections.append(f"### 分析参数")
    sections.append(f"")
    sections.append(f"| 参数 | 值 |")
    sections.append(f"|------|----|")
    sections.append(f"| 稳定区间起始 | {stable_start_s if stable_start_s is not None else '未设置'} |")
    sections.append(f"| 稳定区间结束 | {stable_end_s if stable_end_s is not None else '未设置'} |")
    sections.append(f"| 采样帧率 | {sample_fps if sample_fps else '原始帧率'} |")
    sections.append(f"| 帧数限制 | {limit_frames if limit_frames else '无限制'} |")
    sections.append(f"")

    # Source overview
    sections.append(f"### 输入文件")
    sections.append(f"")
    state_files = {state: [v for v in video_rows if v["state"] == state] for state in REQUIRED_STATES}
    for state in REQUIRED_STATES:
        files = state_files[state]
        sections.append(f"- **{state}** ({len(files)} 个文件):")
        for v in files:
            sections.append(f"  - `{v.get('state_label', '')}` — {v['frame_count']} 帧, {v['good_frames']} GOOD / {v['warning_frames']} WARNING / {v['ng_frames']} NG")
    sections.append(f"")

    # ── 2. Data Overview ──
    sections.append(f"## 2. 数据概况")
    sections.append(f"")
    total_frames = sum(int(v["frame_count"]) for v in video_rows)
    sections.append(f"- **总处理帧数:** {total_frames}")
    sections.append(f"- **视频文件数:** {len(video_rows)}")
    if errors:
        sections.append(f"- **⚠ 错误文件数:** {len(errors)} (详见 [错误列表](#7-错误列表))")
    sections.append(f"")

    # ── 3. State Summary ──
    sections.append(f"## 3. 三状态统计汇总")
    sections.append(f"")
    sections.append(_build_state_summary_table(state_rows))
    sections.append(f"")

    # ── 4. State Comparisons ──
    sections.append(f"## 4. 三状态差异对比")
    sections.append(f"")
    normal_row = next((r for r in state_rows if r["state"] == "normal"), None)
    sections.extend(_build_state_comparison_section(state_rows, normal_row))
    sections.append(f"")

    # ── 5. Key Observations ──
    sections.append(f"## 5. 关键观察")
    sections.append(f"")
    sections.extend(_build_key_observations(state_rows, frame_rows))
    sections.append(f"")

    # ── 6. Discrimination Rules ──
    sections.append(f"## 6. 判别规则建议")
    sections.append(f"")
    sections.extend(_build_discrimination_rules(state_rows, frame_rows))
    sections.append(f"")

    # ── 7. Figures ──
    if figures_dir and figure_paths:
        sections.append(f"## 7. 图表")
        sections.append(f"")
        for fig_path in figure_paths:
            rel = f"figures/{fig_path.name}"
            sections.append(f"### {fig_path.stem.replace('_', ' ').title()}")
            sections.append(f"")
            sections.append(f"![{fig_path.stem}]({rel})")
            sections.append(f"")
    elif figures_skipped_reason:
        sections.append(f"## 7. 图表")
        sections.append(f"")
        sections.append(f"*图表跳过: {figures_skipped_reason}*")
        sections.append(f"")

    # ── 8. Errors ──
    if errors:
        sections.append(f"## 8. 错误列表")
        sections.append(f"")
        sections.append(f"| 状态 | 文件 | 错误类型 | 错误信息 |")
        sections.append(f"|------|------|----------|----------|")
        for err in errors:
            sections.append(f"| {err['state']} | `{err['source_path']}` | {err['error_type']} | {err['error_message']} |")
        sections.append(f"")

    # ── 9. Output File Index ──
    sections.append(f"## 9. 输出文件索引")
    sections.append(f"")
    sections.append(f"| 文件 | 路径 |")
    sections.append(f"|------|------|")
    sections.append(f"| 逐帧特征 | `frame_features.csv` |")
    sections.append(f"| 视频汇总 | `video_summary.csv` |")
    sections.append(f"| 状态汇总 | `state_summary.csv` |")
    if figures_dir:
        sections.append(f"| 图表目录 | `figures/` |")
    sections.append(f"| 本报告 | `report.md` |")
    if errors:
        sections.append(f"| 错误记录 | `errors.csv` |")
    sections.append(f"| 运行元数据 | `run_metadata.json` |")
    sections.append(f"")

    # ── Footer: Reproducible command ──
    sections.append(f"## 10. 复现命令")
    sections.append(f"")
    sections.append(f"```bash")
    cmd = f"python tools/analyze_current_experiment.py {config_path}"
    if limit_frames:
        cmd += f" --limit-frames {limit_frames}"
    if not figures_dir:
        cmd += " --no-figures"
    sections.append(cmd)
    sections.append(f"```")
    sections.append(f"")

    path.write_text("\n".join(sections), encoding="utf-8")
    return path


def _build_state_summary_table(state_rows: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    lines.append("| 指标 | normal | current_up | current_down |")
    lines.append("|------|--------|------------|--------------|")
    metrics = [
        ("帧数", "frame_count"),
        ("GOOD比例", "good_ratio"),
        ("WARNING比例", "warning_ratio"),
        ("NG比例", "ng_ratio"),
        ("面积均值 (px²)", "area_mean"),
        ("面积标准差", "area_std"),
        ("面积变异系数", "area_cv"),
        ("宽度均值 (px)", "width_mean"),
        ("宽度标准差", "width_std"),
        ("高度均值 (px)", "height_mean"),
        ("高度标准差", "height_std"),
        ("长宽比均值", "aspect_ratio_mean"),
        ("偏移绝对值均值 (px)", "deviation_abs_mean"),
        ("过曝比例均值", "overexposed_mean"),
    ]
    rows_map = {r["state"]: r for r in state_rows}
    for label, key in metrics:
        vals = [rows_map.get(s, {}).get(key, "") for s in REQUIRED_STATES]
        formatted = [_fmt_metric(v) for v in vals]
        lines.append(f"| {label} | {formatted[0]} | {formatted[1]} | {formatted[2]} |")
    return "\n".join(lines)


def _build_state_comparison_section(
    state_rows: list[dict[str, Any]],
    normal_row: dict[str, Any] | None,
) -> list[str]:
    lines: list[str] = []
    if normal_row is None:
        lines.append("*无法计算差异: normal 状态数据缺失*")
        return lines

    comparisons = [
        ("current_up", "电流增加"),
        ("current_down", "电流减少"),
    ]
    metrics_for_comparison = [
        ("area_mean", "平均熔池面积", "%"),
        ("width_mean", "平均宽度", "%"),
        ("height_mean", "平均高度", "%"),
        ("area_cv", "面积变异系数 CV", "pp"),
        ("ng_ratio", "NG 比例", "pp"),
    ]

    for state_key, state_desc in comparisons:
        row = next((r for r in state_rows if r["state"] == state_key), None)
        if row is None:
            lines.append(f"**{state_desc}:** 数据缺失")
            lines.append(f"")
            continue

        lines.append(f"### {state_desc} (`{state_key}`) 相对 normal 基准")
        lines.append(f"")
        for label, key, unit in metrics_for_comparison:
            normal_val = _parse_float(normal_row.get(key))
            state_val = _parse_float(row.get(key))
            if normal_val is not None and state_val is not None and normal_val != 0:
                if unit == "%":
                    change = (state_val - normal_val) / normal_val * 100
                    direction = "增加" if change > 0 else "降低" if change < 0 else "无变化"
                    lines.append(
                        f"- **{label}:** {_fmt_metric(state_val)} vs {_fmt_metric(normal_val)} "
                        f"（{direction} {abs(change):.1f}%）"
                    )
                elif unit == "pp":
                    diff = state_val - normal_val
                    direction = "上升" if diff > 0 else "下降" if diff < 0 else "无变化"
                    lines.append(
                        f"- **{label}:** {_fmt_metric(state_val)} vs {_fmt_metric(normal_val)} "
                        f"（{direction} {abs(diff):.2f} 个百分点）"
                    )
            elif state_val is not None and normal_val is not None:
                diff = state_val - normal_val
                direction = "增加" if diff > 0 else "降低" if diff < 0 else "无变化"
                lines.append(
                    f"- **{label}:** {_fmt_metric(state_val)} vs {_fmt_metric(normal_val)} "
                    f"（{direction} {abs(diff):.4f}）"
                )
        lines.append(f"")
    return lines


def _build_key_observations(
    state_rows: list[dict[str, Any]],
    frame_rows: list[dict[str, Any]],
) -> list[str]:
    lines: list[str] = []
    rows_map = {r["state"]: r for r in state_rows}
    normal = rows_map.get("normal")

    if normal is None:
        lines.append("*无 normal 基准数据，跳过关键观察*")
        return lines

    # Area change observation
    normal_area = _parse_float(normal.get("area_mean"))
    for state_key, label in [("current_up", "电流增加"), ("current_down", "电流减少")]:
        row = rows_map.get(state_key)
        if row is None or normal_area is None:
            continue
        state_area = _parse_float(row.get("area_mean"))
        if state_area is not None and normal_area > 0:
            change_pct = (state_area - normal_area) / normal_area * 100
            direction = "增大" if change_pct > 0 else "减小"
            lines.append(
                f"- **{label}:** 相较正常状态，平均熔池面积{direction} {abs(change_pct):.1f}%。"
            )

    # Width change observation
    normal_width = _parse_float(normal.get("width_mean"))
    for state_key, label in [("current_up", "电流增加"), ("current_down", "电流减少")]:
        row = rows_map.get(state_key)
        if row is None or normal_width is None:
            continue
        state_width = _parse_float(row.get("width_mean"))
        if state_width is not None and normal_width > 0:
            change_pct = (state_width - normal_width) / normal_width * 100
            direction = "增大" if change_pct > 0 else "减小"
            lines.append(
                f"- **{label}:** 相较正常状态，平均熔池宽度{direction} {abs(change_pct):.1f}%。"
            )

    # CV observation
    normal_cv = _parse_float(normal.get("area_cv"))
    for state_key, label in [("current_up", "电流增加"), ("current_down", "电流减少")]:
        row = rows_map.get(state_key)
        if row is None or normal_cv is None:
            continue
        state_cv = _parse_float(row.get("area_cv"))
        if state_cv is not None:
            cv_diff = state_cv - normal_cv
            interpretation = "波动更大" if cv_diff > 0.01 else "波动更小" if cv_diff < -0.01 else "波动相近"
            lines.append(
                f"- **{label}:** 面积变异系数 {interpretation}（CV: {_fmt_metric(state_cv)} vs normal: {_fmt_metric(normal_cv)}）。"
            )

    # NG ratio observation
    normal_ng = _parse_float(normal.get("ng_ratio"))
    for state_key, label in [("current_up", "电流增加"), ("current_down", "电流减少")]:
        row = rows_map.get(state_key)
        if row is None or normal_ng is None:
            continue
        state_ng = _parse_float(row.get("ng_ratio"))
        if state_ng is not None:
            if state_ng > 0.1:
                lines.append(f"- **⚠ {label}:** NG 比例偏高 ({state_ng*100:.1f}%)，需关注电流状态对焊接质量的影响。")
            elif state_ng < 0.01:
                lines.append(f"- **{label}:** NG 比例极低 ({state_ng*100:.1f}%)，过程稳定。")

    return lines


def _build_discrimination_rules(
    state_rows: list[dict[str, Any]],
    frame_rows: list[dict[str, Any]],
) -> list[str]:
    lines: list[str] = []
    rows_map = {r["state"]: r for r in state_rows}
    normal = rows_map.get("normal")

    if normal is None:
        lines.append("*无 normal 基准数据，无法生成判别规则*")
        return lines

    lines.append("### 正常状态基准范围")
    lines.append("")
    lines.append("以 `normal` 状态为基准，计算 ±2σ 范围：")
    lines.append("")

    normal_rules: list[tuple[str, float, float]] = []
    for key, label in [("area_mean", "面积均值"), ("width_mean", "宽度均值"), ("height_mean", "高度均值")]:
        m = _parse_float(normal.get(key))
        s = _parse_float(normal.get(key.replace("_mean", "_std")))
        if m is not None and s is not None:
            lower = m - 2 * s
            upper = m + 2 * s
            lines.append(f"- **{label}:** {_fmt_metric(lower)} – {_fmt_metric(upper)}")
            normal_rules.append((key, lower, upper))
    lines.append("")

    lines.append("### 判别建议")
    lines.append("")

    area_key, area_low, area_high = normal_rules[0] if len(normal_rules) > 0 else ("area_mean", 0.0, 0.0)
    width_key, width_low, width_high = normal_rules[1] if len(normal_rules) > 1 else ("width_mean", 0.0, 0.0)

    for state_key, label in [("current_up", "电流增加（current_up）"), ("current_down", "电流减少（current_down）")]:
        row = rows_map.get(state_key)
        if row is None:
            continue
        state_area = _parse_float(row.get("area_mean"))
        state_width = _parse_float(row.get("width_mean"))

        lines.append(f"#### {label}")
        lines.append(f"")
        if state_area is not None:
            if state_area > area_high:
                lines.append(
                    f"- ✅ **面积均值** ({_fmt_metric(state_area)}) **超过** normal 上限 ({_fmt_metric(area_high)})"
                )
            elif state_area < area_low:
                lines.append(
                    f"- ✅ **面积均值** ({_fmt_metric(state_area)}) **低于** normal 下限 ({_fmt_metric(area_low)})"
                )
            else:
                lines.append(
                    f"- ➡ **面积均值** ({_fmt_metric(state_area)}) 在 normal 基准范围内"
                )

        if state_width is not None:
            if state_width > width_high:
                lines.append(
                    f"- ✅ **宽度均值** ({_fmt_metric(state_width)}) **超过** normal 上限 ({_fmt_metric(width_high)})"
                )
            elif state_width < width_low:
                lines.append(
                    f"- ✅ **宽度均值** ({_fmt_metric(state_width)}) **低于** normal 下限 ({_fmt_metric(width_low)})"
                )
            else:
                lines.append(
                    f"- ➡ **宽度均值** ({_fmt_metric(state_width)}) 在 normal 基准范围内"
                )
        lines.append(f"")

    # Summary rule
    lines.append("### 综合判别规则")
    lines.append("")
    lines.append("```text")
    lines.append(f"若 area_mean > {_fmt_metric(area_high)}，且 width_mean 同时升高，可判定为电流偏大倾向。")
    lines.append(f"若 area_mean < {_fmt_metric(area_low)}，且 width_mean 同时降低，可判定为电流偏小倾向。")
    lines.append("```")
    lines.append("")

    return lines


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 2: Figure Generation
# ═══════════════════════════════════════════════════════════════════════════════


def generate_experiment_figures(
    frame_rows: list[dict[str, Any]],
    video_rows: list[dict[str, Any]],
    figures_dir: str | Path,
) -> tuple[tuple[Path, ...], str | None]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return (), "matplotlib is not installed"

    output = Path(figures_dir)
    output.mkdir(parents=True, exist_ok=True)
    figure_paths = [
        _plot_time_compare(plt, frame_rows, "area_px", "Melt pool area (px²)", output / "area_time_compare.png"),
        _plot_time_compare(plt, frame_rows, "width_px", "Melt pool width (px)", output / "width_time_compare.png"),
        _plot_time_compare(plt, frame_rows, "height_px", "Melt pool height (px)", output / "height_time_compare.png"),
        _plot_time_compare(plt, frame_rows, "deviation_px", "Signed deviation (px)", output / "deviation_time_compare.png"),
        _plot_boxplot(plt, frame_rows, "area_px", "Area distribution (px²)", output / "area_boxplot.png"),
        _plot_boxplot(plt, frame_rows, "width_px", "Width distribution (px)", output / "width_boxplot.png"),
        _plot_boxplot(plt, frame_rows, "height_px", "Height distribution (px)", output / "height_boxplot.png"),
        _plot_boxplot(plt, video_rows, "area_cv", "Area CV distribution", output / "area_cv_boxplot.png"),
        _plot_scatter(plt, frame_rows, "area_px", "width_px", "Area (px²)", "Width (px)", output / "area_width_scatter.png"),
        _plot_scatter(plt, frame_rows, "area_px", "deviation_px", "Area (px²)", "Signed deviation (px)", output / "area_deviation_scatter.png"),
    ]
    return tuple(figure_paths), None


# ═══════════════════════════════════════════════════════════════════════════════
# Frame / Pool / Summary Row Builders
# ═══════════════════════════════════════════════════════════════════════════════


def _frame_result_to_row(
    experiment_id: str,
    source: SourceSpec,
    result: FrameProcessResult,
    fps: float,
) -> dict[str, Any]:
    record = result.record
    geometry = result.geometry
    deviation = record.deviation
    extra = record.extra or {}
    frame_number = int(record.frame_number)
    no_detection = 1 if geometry.area_px <= 0 else 0
    pool_count = len(result.pool_instances) if result.pool_instances else (1 if geometry.area_px > 0 else 0)

    return {
        "experiment_id": experiment_id,
        "state": source.state,
        "state_label": source.label,
        "video_id": source.video_id,
        "source_path": str(source.path),
        "frame_number": frame_number,
        "time_s": _round((frame_number - 1) / fps if fps > 0 else 0.0),
        "status": record.status.value,
        "confidence": _round(record.confidence),
        "area_px": _round(geometry.area_px),
        "width_px": _round(geometry.width_px),
        "height_px": _round(geometry.height_px),
        "aspect_ratio": _round(geometry.aspect_ratio),
        "center_x": _round(geometry.center_x),
        "center_y": _round(geometry.center_y),
        "deviation_px": _round(deviation.signed_deviation_px if deviation else None),
        "deviation_mm": _round(deviation.signed_deviation_mm if deviation else None),
        "deviation_direction": deviation.direction if deviation else "",
        "anomaly_codes": ";".join(record.anomaly_codes or []),
        "overexposed_ratio": _round(extra.get("overexposed_ratio")),
        "stability_status": str(extra.get("stability_status", "")),
        "pool_count": pool_count,
        "area_mm2": _round(geometry.area_mm2),
        "width_mm": _round(geometry.width_mm),
        "height_mm": _round(geometry.height_mm),
        "perimeter_px": _round(geometry.perimeter_px),
        "circularity": _round(geometry.circularity),
        "angle_deg": _round(geometry.angle_deg),
        "no_detection_flag": no_detection,
    }


def _pool_to_row(
    experiment_id: str,
    source: SourceSpec,
    result: FrameProcessResult,
    pool: Any,
    fps: float,
) -> dict[str, Any]:
    """Convert a PoolInstance to a dict row for pool_features.csv."""
    frame_number = int(result.record.frame_number)
    g = pool.geometry
    m = pool.metrics
    cm = m.centroid_offset_mm
    lr_mm2 = m.left_right_area_diff_mm2
    return {
        "experiment_id": experiment_id,
        "state": source.state,
        "state_label": source.label,
        "video_id": source.video_id,
        "frame_number": frame_number,
        "time_s": _round((frame_number - 1) / fps if fps > 0 else 0.0),
        "pool_id": pool.pool_id,
        "area_px": _round(g.area_px),
        "area_mm2": _round(g.area_mm2),
        "width_px": _round(g.width_px),
        "height_px": _round(g.height_px),
        "aspect_ratio": _round(g.aspect_ratio),
        "center_x": _round(g.center_x),
        "center_y": _round(g.center_y),
        "confidence": _round(pool.confidence),
        "status": pool.status.value,
        "centroid_offset_px": _round(m.centroid_offset_px),
        "centroid_offset_mm": _round(cm),
        "left_right_area_diff_px2": _round(m.left_right_area_diff_px2),
        "left_right_area_diff_mm2": _round(lr_mm2),
        "area_sliding_variance": _round(m.area_sliding_variance),
        "area_fluctuation_percent": _round(m.area_fluctuation_percent),
    }


def _summary_row(
    experiment_id: str,
    source: SourceSpec,
    rows: list[dict[str, Any]],
    processed_frames: int,
    video_count: int,
    window_size_frames: int = 30,
) -> dict[str, Any]:
    frame_count = len(rows)
    statuses = [str(row["status"]) for row in rows]
    good = statuses.count("GOOD")
    warning = statuses.count("WARNING")
    ng = statuses.count("NG")
    error = statuses.count("ERROR")
    area_values = _float_values(rows, "area_px")
    width_values = _float_values(rows, "width_px")
    height_values = _float_values(rows, "height_px")
    aspect_values = _float_values(rows, "aspect_ratio")
    deviation_values = [abs(value) for value in _float_values(rows, "deviation_px")]
    overexposed_values = _float_values(rows, "overexposed_ratio")
    perimeter_values = _float_values(rows, "perimeter_px")
    circularity_values = _float_values(rows, "circularity")
    pool_count_values = _float_values(rows, "pool_count")
    area_mean_v = _mean(area_values)
    area_std_v = _std(area_values)
    return {
        "experiment_id": experiment_id,
        "state": source.state,
        "state_label": source.label,
        "video_count": video_count,
        "frame_count": frame_count,
        "processed_frames": processed_frames,
        "good_frames": good,
        "warning_frames": warning,
        "ng_frames": ng,
        "error_frames": error,
        "good_ratio": _ratio(good, frame_count),
        "warning_ratio": _ratio(warning, frame_count),
        "ng_ratio": _ratio(ng, frame_count),
        "error_ratio": _ratio(error, frame_count),
        "area_mean": area_mean_v,
        "area_std": area_std_v,
        "area_cv": _round(area_std_v / area_mean_v if area_mean_v not in ("", 0) else ""),
        "width_mean": _mean(width_values),
        "width_std": _std(width_values),
        "height_mean": _mean(height_values),
        "height_std": _std(height_values),
        "aspect_ratio_mean": _mean(aspect_values),
        "deviation_abs_mean": _mean(deviation_values),
        "deviation_abs_std": _std(deviation_values),
        "overexposed_mean": _mean(overexposed_values),
        "pool_count_mean": _mean(pool_count_values),
        "perimeter_mean": _mean(perimeter_values),
        "circularity_mean": _mean(circularity_values),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 7: Run Metadata
# ═══════════════════════════════════════════════════════════════════════════════


def _write_run_metadata(
    output: Path,
    config: ExperimentConfig,
    sources: list[SourceSpec],
    processed_frames: int,
    errors: list[dict[str, Any]],
) -> Path:
    from src.version import __version__

    path = output / "run_metadata.json"
    metadata: dict[str, Any] = {
        "experiment_id": config.experiment_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "software_version": str(__version__),
        "output_dir": str(output.resolve()),
        "configuration": {
            "states": {
                s: {
                    "label": config.states[s].label,
                    "source_dir": str(config.states[s].source_dir),
                }
                for s in REQUIRED_STATES
            },
            "analysis": config.analysis,
        },
        "input_videos": [
            {
                "state": src.state,
                "video_id": src.video_id,
                "path": str(src.path),
            }
            for src in sources
        ],
        "processed_frames": processed_frames,
        "error_count": len(errors),
    }

    # Include model/calibration/recipe versions if available from pipeline config
    try:
        from src.pipeline.offline import load_pipeline_config
        pipe_cfg = load_pipeline_config()
        metadata["versions"] = {
            "model_version": pipe_cfg.model_version,
            "calibration_version": pipe_cfg.calibration.calibration_version,
            "recipe_version": pipe_cfg.recipe_version,
        }
    except Exception:
        pass

    path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 4: Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _limit_rows_per_source(
    rows: list[dict[str, Any]],
    limit: int,
) -> list[dict[str, Any]]:
    """Limit the number of rows per unique video_id."""
    counts: dict[str, int] = {}
    result: list[dict[str, Any]] = []
    for row in rows:
        vid = str(row.get("video_id", ""))
        if counts.get(vid, 0) >= limit:
            continue
        counts[vid] = counts.get(vid, 0) + 1
        result.append(row)
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# Plot Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _plot_time_compare(plt, rows: list[dict[str, Any]], key: str, ylabel: str, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(9, 5), dpi=140)
    has_data = False
    for state in REQUIRED_STATES:
        state_rows = [row for row in rows if row["state"] == state]
        # Group values by rounded time_s (0.01s bins to align across videos)
        time_bins: dict[float, list[float]] = {}
        for row in state_rows:
            t = round(float(row.get("time_s", 0)), 2)
            v = row.get(key)
            if v not in ("", None):
                time_bins.setdefault(t, []).append(float(v))
        if not time_bins:
            continue
        times = sorted(time_bins.keys())
        means = [mean(time_bins[t]) for t in times]
        stds = [pstdev(time_bins[t]) if len(time_bins[t]) > 1 else 0.0 for t in times]
        has_data = True
        color = _state_color(state)
        ax.plot(times, means, color=color, linewidth=2.2, label=f"{state} (mean)")
        ax.fill_between(
            times,
            [m - s for m, s in zip(means, stds)],
            [m + s for m, s in zip(means, stds)],
            color=color, alpha=0.12,
        )
    _finish_axes(plt, fig, ax, has_data, "Time comparison (mean ± 1σ)", "Time (s)", ylabel, path)
    return path


def _plot_boxplot(plt, rows: list[dict[str, Any]], key: str, ylabel: str, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7, 5), dpi=140)
    grouped = [_float_values([row for row in rows if row["state"] == state], key) for state in REQUIRED_STATES]
    has_data = any(grouped)
    if has_data:
        box = ax.boxplot(grouped, patch_artist=True)
        ax.set_xticklabels(REQUIRED_STATES)
        for patch, state in zip(box["boxes"], REQUIRED_STATES):
            patch.set_facecolor(_state_color(state))
            patch.set_alpha(0.35)
    _finish_axes(plt, fig, ax, has_data, "State distribution", "State", ylabel, path)
    return path


def _plot_scatter(
    plt,
    rows: list[dict[str, Any]],
    x_key: str,
    y_key: str,
    xlabel: str,
    ylabel: str,
    path: Path,
) -> Path:
    fig, ax = plt.subplots(figsize=(7, 5), dpi=140)
    has_data = False
    for state in REQUIRED_STATES:
        state_rows = [row for row in rows if row["state"] == state]
        xs = _float_values(state_rows, x_key)
        ys = _float_values(state_rows, y_key)
        if xs and ys and len(xs) == len(ys):
            has_data = True
            ax.scatter(xs, ys, s=18, alpha=0.65, color=_state_color(state), label=state)
    _finish_axes(plt, fig, ax, has_data, "Feature scatter", xlabel, ylabel, path)
    return path


def _finish_axes(plt, fig, ax, has_data: bool, title: str, xlabel: str, ylabel: str, path: Path) -> None:
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.25)
    if has_data:
        handles, labels = ax.get_legend_handles_labels()
        if labels:
            ax.legend()
    else:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _state_color(state: str) -> str:
    return {
        "normal": "#2563eb",
        "current_up": "#dc2626",
        "current_down": "#16a34a",
    }.get(state, "#6b7280")


# ═══════════════════════════════════════════════════════════════════════════════
# Utility Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _float_values(rows: list[dict[str, Any]], key: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        value = row.get(key)
        if value in ("", None):
            continue
        values.append(float(value))
    return values


def _mean(values: list[float]) -> float | str:
    if not values:
        return ""
    return _round(mean(values))


def _std(values: list[float]) -> float | str:
    if not values:
        return ""
    return _round(pstdev(values))


def _ratio(count: int, total: int) -> float | str:
    if total <= 0:
        return ""
    return _round(count / total)


def _round(value: Any) -> float | str:
    if value is None or value == "":
        return ""
    return round(float(value), 6)


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _parse_float(value: Any) -> float | None:
    """Parse a value that might be a string (empty) or number to float or None."""
    if value in ("", None):
        return None
    return float(value)


def _fmt_metric(value: Any) -> str:
    """Format a metric value for display in markdown tables."""
    if value in ("", None):
        return "N/A"
    v = float(value)
    if abs(v) < 0.001:
        return f"{v:.6f}"
    if abs(v) < 1:
        return f"{v:.4f}"
    if abs(v) < 100:
        return f"{v:.2f}"
    if abs(v) < 10000:
        return f"{v:.1f}"
    return f"{v:.0f}"


def _source_fps(path: Path) -> float:
    if cv2 is None:
        return 30.0
    if path.suffix.lower() in IMAGE_SUFFIXES:
        return 1.0
    cap = cv2.VideoCapture(str(path))
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS)) if cap.isOpened() else 0.0
        return fps if fps > 0 else 30.0
    finally:
        cap.release()
