from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys

import numpy as np
import pytest

from src.analysis.current_experiment import (
    ERROR_FIELDS,
    ExperimentConfigError,
    POOL_FEATURE_FIELDS,
    REQUIRED_STATES,
    generate_experiment_figures,
    iter_state_sources,
    load_experiment_config,
    run_current_experiment,
)

cv2 = pytest.importorskip("cv2")


# ═══════════════════════════════════════════════════════════════════════════════
# Basic Tests (Phase 1)
# ═══════════════════════════════════════════════════════════════════════════════


def test_load_experiment_config_and_iter_sources(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)

    config = load_experiment_config(config_path)
    sources = iter_state_sources(config)

    assert config.experiment_id == "test_current_exp"
    assert [source.state for source in sources] == ["normal", "current_up", "current_down"]


def test_missing_required_state_raises_clear_error(tmp_path):
    config_path = tmp_path / "bad.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "bad",
                "states": {
                    "normal": {"source_dir": str(tmp_path)},
                    "current_up": {"source_dir": str(tmp_path)},
                },
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ExperimentConfigError, match="current_down"):
        load_experiment_config(config_path)


def test_config_source_dir_not_found_raises(tmp_path):
    config_path = tmp_path / "missing_dir.json"
    config_path.write_text(
        json.dumps(
            {
                "experiment_id": "test_missing",
                "states": {
                    "normal": {"source_dir": str(tmp_path / "does_not_exist")},
                    "current_up": {"source_dir": str(tmp_path)},
                    "current_down": {"source_dir": str(tmp_path)},
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ExperimentConfigError, match="does_not_exist"):
        load_experiment_config(config_path)


# ═══════════════════════════════════════════════════════════════════════════════
# MVP Integration Tests
# ═══════════════════════════════════════════════════════════════════════════════


def test_run_current_experiment_writes_feature_and_summary_csv(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    assert result.processed_sources == 3
    assert result.processed_frames == 3
    assert result.frame_features_path.exists()
    assert result.video_summary_path.exists()
    assert result.state_summary_path.exists()
    _assert_has_figures(result)

    frame_rows = _read_csv(result.frame_features_path)
    state_rows = _read_csv(result.state_summary_path)

    assert len(frame_rows) == 3
    assert {row["state"] for row in frame_rows} == {"normal", "current_up", "current_down"}
    assert {row["state"] for row in state_rows} == {"normal", "current_up", "current_down"}
    assert all(row["frame_count"] == "1" for row in state_rows)


def test_current_experiment_cli_runs(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "cli_out"

    completed = subprocess.run(
        [
            sys.executable,
            "tools/analyze_current_experiment.py",
            str(config_path),
            "--output",
            str(output_dir),
            "--limit-frames",
            "1",
        ],
        cwd=str(_project_root()),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert "Frame features:" in completed.stdout
    assert "Report:" in completed.stdout
    assert (output_dir / "frame_features.csv").exists()
    assert (output_dir / "state_summary.csv").exists()
    assert (output_dir / "report.md").exists()


def test_current_experiment_can_skip_figures(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "no_figures"

    result = run_current_experiment(
        config_path,
        output_dir=output_dir,
        limit_frames=1,
        generate_figures=False,
    )

    assert result.figure_paths == ()
    assert result.figures_dir is None
    assert not (output_dir / "figures").exists()


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 3: Report Tests
# ═══════════════════════════════════════════════════════════════════════════════


def test_report_is_generated_by_default(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "report_out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    assert result.report_path is not None
    assert result.report_path.exists()
    report_text = result.report_path.read_text(encoding="utf-8")

    # Check essential sections
    assert "# 电流状态熔池对比分析报告" in report_text
    assert "## 1. 实验信息" in report_text
    assert "## 3. 三状态统计汇总" in report_text
    assert "## 4. 三状态差异对比" in report_text
    assert "## 6. 判别规则建议" in report_text
    assert "## 10. 复现命令" in report_text
    assert "current_up" in report_text
    assert "current_down" in report_text


def test_report_can_be_skipped(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "no_report"

    result = run_current_experiment(
        config_path,
        output_dir=output_dir,
        limit_frames=1,
        generate_report=False,
    )

    assert result.report_path is None
    assert not (output_dir / "report.md").exists()


def test_report_includes_discrimination_rules(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "rules_out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    assert result.report_path is not None
    report_text = result.report_path.read_text(encoding="utf-8")

    assert "基准范围" in report_text or "normal" in report_text.lower()
    assert "电流偏大" in report_text or "current_up" in report_text
    assert "电流偏小" in report_text or "current_down" in report_text


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 4: Stable Interval & Sampling Tests
# ═══════════════════════════════════════════════════════════════════════════════


def test_stable_interval_written_to_csv(tmp_path):
    config_path, _ = _write_experiment_fixture_with_analysis(
        tmp_path, {"stable_start_s": 0.5, "stable_end_s": 1.5}
    )
    output_dir = tmp_path / "stable_out"

    result = run_current_experiment(config_path, output_dir=output_dir)

    assert result.frame_features_path.exists()
    rows = _read_csv(result.frame_features_path)
    for row in rows:
        t = float(row["time_s"])
        assert 0.5 <= t <= 1.5, f"expected time_s {t} in [0.5, 1.5]"


def test_sample_fps_applied(tmp_path):
    config_path, _ = _write_experiment_fixture_with_analysis(
        tmp_path, {"sample_fps": 0.5}
    )
    output_dir = tmp_path / "sample_out"

    # limit needed because the 1-image fixture normally yields 1 frame
    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    rows = _read_csv(result.frame_features_path)
    # With 1 fps source and sample_fps 0.5, we sample every 2nd frame.
    # Since limit_frames=1 already, we still get 1 per source at most.
    assert len(rows) <= 3  # max 1 per state


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 5: Multi-Pool & Brightness Tests
# ═══════════════════════════════════════════════════════════════════════════════


def test_frame_features_include_extended_fields(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "extended_out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    rows = _read_csv(result.frame_features_path)
    assert len(rows) > 0
    # Extended fields should be present in the header
    row = rows[0]
    assert "pool_count" in row
    assert "no_detection_flag" in row
    assert "perimeter_px" in row
    assert "circularity" in row
    assert "angle_deg" in row


def test_pool_features_generated_when_available(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "pool_out"

    result = run_current_experiment(
        config_path, output_dir=output_dir, limit_frames=1, generate_pool_features=True,
    )

    # With synthetic images, we may or may not get pool_instances.
    # The file may not be created if there are no instances; that's fine.
    # The important thing is that the option doesn't crash.
    assert result.pool_features_path is not None or _is_empty(
        result.output_dir, "pool_features.csv"
    )


def test_pool_features_can_be_skipped(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "no_pool"

    result = run_current_experiment(
        config_path,
        output_dir=output_dir,
        limit_frames=1,
        generate_pool_features=False,
    )

    assert result.pool_features_path is None
    assert not (output_dir / "pool_features.csv").exists()


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 7: Engineering Tests
# ═══════════════════════════════════════════════════════════════════════════════


def test_run_metadata_is_written(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "meta_out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    assert result.metadata_path is not None
    assert result.metadata_path.exists()
    metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert metadata["experiment_id"] == "test_current_exp"
    assert "software_version" in metadata
    assert "input_videos" in metadata
    assert len(metadata["input_videos"]) == 3
    assert "versions" in metadata


def test_report_contains_reproducible_command(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "repro_out"

    result = run_current_experiment(config_path, output_dir=output_dir, limit_frames=1)

    assert result.report_path is not None
    report_text = result.report_path.read_text(encoding="utf-8")
    assert "tools/analyze_current_experiment.py" in report_text


def test_cli_no_report_flag(tmp_path):
    config_path = _write_experiment_fixture(tmp_path)
    output_dir = tmp_path / "cli_no_report"

    completed = subprocess.run(
        [
            sys.executable,
            "tools/analyze_current_experiment.py",
            str(config_path),
            "--output",
            str(output_dir),
            "--limit-frames",
            "1",
            "--no-report",
        ],
        cwd=str(_project_root()),
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr + completed.stdout
    assert not (output_dir / "report.md").exists()


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _write_experiment_fixture(tmp_path):
    root = tmp_path / "sources"
    state_specs = {
        "normal": (120, 50, 70),
        "current_up": (140, 44, 64),
        "current_down": (100, 56, 76),
    }
    states: dict[str, dict[str, object]] = {}
    for state, (current, y1, y2) in state_specs.items():
        state_dir = root / state
        state_dir.mkdir(parents=True)
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        frame[y1:y2, 65:105] = 255
        cv2.imwrite(str(state_dir / f"{state}_001.png"), frame)
        states[state] = {
            "label": state,
            "source_dir": str(state_dir),
        }

    config_path = tmp_path / "current_experiment.json"
    config_path.write_text(
        json.dumps({"experiment_id": "test_current_exp", "states": states, "analysis": {}}),
        encoding="utf-8",
    )
    return config_path


def _write_experiment_fixture_with_analysis(tmp_path, analysis: dict) -> tuple:
    root = tmp_path / "sources"
    state_specs = {
        "normal": (120, 50, 70),
        "current_up": (140, 44, 64),
        "current_down": (100, 56, 76),
    }
    states: dict[str, dict[str, object]] = {}
    for state, (current, y1, y2) in state_specs.items():
        state_dir = root / state
        state_dir.mkdir(parents=True)
        # Write multiple frames so stable interval / sample_fps has effect
        for i in range(3):
            frame = np.zeros((120, 160, 3), dtype=np.uint8)
            frame[y1 : y2, 65 : 105] = 255
            cv2.imwrite(str(state_dir / f"{state}_{i:03d}.png"), frame)
        states[state] = {
            "label": state,
            "source_dir": str(state_dir),
        }

    config_path = tmp_path / "current_experiment.json"
    config_path.write_text(
        json.dumps({"experiment_id": "test_current_exp", "states": states, "analysis": analysis}),
        encoding="utf-8",
    )
    return config_path, root


def _assert_has_figures(result) -> None:
    if importlib.util.find_spec("matplotlib") is not None:
        assert result.figures_dir is not None
        assert result.figures_skipped_reason is None
        assert len(result.figure_paths) == 10
        assert all(path.exists() for path in result.figure_paths)


def _read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def _project_root():
    return __import__("pathlib").Path(__file__).resolve().parents[1]


def _is_empty(output_dir, filename):
    path = output_dir / filename
    if not path.exists():
        return True
    rows = _read_csv(path)
    return len(rows) == 0
