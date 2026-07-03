# Task Plan: Industrial Melt Pool Analyzer Implementation

## Goal

Implement the project in phases according to `CLAUDE.md`, starting from a testable engineering skeleton and core algorithm modules, then expanding toward camera SDK, AI inference, UI, persistence, diagnostics, packaging, and acceptance testing.

## Phase 1: Project Scaffold and Core Contracts

Status: complete

- Create required directory structure.
- Add configuration templates.
- Add dataclasses, enums, and module boundaries.
- Add initial CLI entrypoint.

## Phase 2: Core Measurement and Analysis

Status: complete

- Implement melt pool geometry measurement using calibrated masks.
- Implement weld seam deviation as point-to-line distance.
- Implement stability window statistics.
- Implement anomaly detection.
- Implement GOOD/WARNING/NG rule engine.

## Phase 3: Data, Logging, Monitoring, Diagnostics

Status: complete

- Implement SQLite schema and database helper.
- Implement structured logging setup.
- Implement performance monitor with psutil/pynvml fallback.
- Implement diagnostic bundle export.

## Phase 4: Camera and Inference Skeleton

Status: complete

- Implement BaseCamera contract.
- Implement OpenCV/video source fallback.
- Implement inference interface and classical fallback segmentor for offline tests.

## Phase 5: UI Skeleton

Status: complete

- Add minimal PyQt6 window structure.
- Keep UI separated from business modules.
- Provide graceful fallback when PyQt6 is not installed.

## Phase 6: Tests and User Instructions

Status: complete

- Add pytest unit tests for core algorithms and database.
- Run available tests.
- Document how to test locally and what dependencies are required.

## Phase 7: Offline End-to-End Detection Pipeline

Status: complete

- Add frame-level processing pipeline: preprocess -> segment -> postprocess -> measure -> deviation -> stability -> anomaly -> judgment -> database.
- Add image/video source execution from `main.py --no-ui --source`.
- Add optional overlay image saving for visual verification.
- Add pipeline tests and testing documentation updates.

## Phase 8: Batch Validation, Export, and Diagnostics CLI

Status: complete

- Support directory input such as `data/test_images`.
- Save an offline summary JSON for each run.
- Add CSV export command for inspection records.
- Add diagnostic bundle command for logs and configs.
- Update tests and testing documentation.

## Phase 9: PyQt6 Live Detection Page

Status: complete

- Add a real-time detection tab for image folders, single images, and videos.
- Display processed overlay frames in the UI.
- Display status, frame number, width, height, area, deviation, confidence and judgment message.
- Add Start, Stop, Single Frame, Open File and Open Directory controls.
- Keep UI code separated from business logic by reusing the offline pipeline.

## Phase 10: Screenshot-Based Qt Designer UI

Status: complete

- Analyze the provided screenshot and document UI regions, controls and mapping.
- Generate a Qt Designer `.ui` file matching the screenshot layout.
- Refactor the PyQt6 main window to load the `.ui` file.
- Connect Designer widgets to the existing offline detection pipeline.

## Phase 11: PyQt5 UI-Only Reference Design

Status: complete

- Analyze the screenshot into UI tree, PyQt5 layout, objectName rules, `.ui` design and loader code.
- Generate a standalone PyQt5 `mainwindow.ui`.
- Generate a standalone PyQt5 `mainwindow.py`.
- Keep the PyQt5 reference UI free of business logic.

## Phase 12: PyQt5 UI Handoff and Validation

Status: complete

- Add a PyQt5 UI README for designers and developers.
- Add a machine-readable objectName inventory.
- Add a standalone UI validation script that does not require PyQt5.
- Add an optional PyQt5-only requirements file.
- Update testing documentation with UI validation commands.

## Phase 13: PyQt5 UI Signal-Slot Skeleton

Status: complete

- Add a signal-slot contract document for the UI-only template.
- Connect buttons and menu actions to placeholder slots.
- Keep placeholder slots free of camera, detection, database, and export logic.
- Add UI helper methods for status lamp and sample value reset.

## Phase 14: PyQt5 UI Display State API and Mock Preview

Status: complete

- Add a UI-only display state dataclass.
- Add a `MainWindow.apply_display_state()` method for future business integration.
- Add a mock preview mode for visual QA without camera/detection/database.
- Document the display update API and mock preview command.

## Phase 15: PyQt5 UI Regression Tests

Status: complete

- Add tests for the Qt Designer objectName validator.
- Add tests for the UI-only display state model.
- Add an optional PyQt5 window smoke test that skips when PyQt5 is unavailable.
- Update testing docs with UI regression test commands.

## Phase 16: PyQt5 UI Visual Snapshot Tool

Status: complete

- Add an offscreen renderer for the PyQt5 UI.
- Save PNG snapshots for visual review.
- Support normal and mock preview states.
- Add optional pytest coverage for snapshot generation.
- Update testing docs with snapshot commands.

## Phase 17: PyQt5 UI Handoff Archive Package

Status: complete

- Add a package script for UI-only handoff/archive artifacts.
- Generate a zip containing Designer UI, loader, display state, docs, validators and requirements.
- Add a manifest with file purpose, size and SHA256.
- Add tests for package contents.
- Update testing docs with package command.

## Phase 18: PyQt5 UI Theme Resource Separation

Status: complete

- Move industrial QSS styling out of the Designer `.ui` file.
- Add an external `theme.qss` loaded by the PyQt5 UI-only window.
- Include the theme file in handoff/archive packaging.
- Add regression tests for theme selectors and UI style separation.
- Update UI README and testing documentation.

## Phase 19: Model Manifest and Version Validation

Status: complete

- Define an industrial model manifest format for model version, backend, files, hash, classes, input size and metrics.
- Add a model manifest loader and validator without requiring YOLO/ONNX runtime dependencies.
- Add a CLI validation tool for model handoff checks.
- Update model documentation and testing instructions.
- Add tests for valid/invalid manifests and loader integration.

## Phase 20: Calibration Manifest and Validation

Status: complete

- Define an industrial calibration manifest format with calibration version, camera/lens metadata, image size, pixel scale, distortion parameters and weld baseline.
- Add calibration manifest loading and validation helpers.
- Add a CLI validation tool for calibration handoff checks.
- Update runtime calibration loading to use the validated manifest structure.
- Update calibration documentation and tests.

## Phase 21: Camera Configuration Validation and Health Diagnostics

Status: complete

- Define camera configuration validation for driver, source, exposure, gain, FPS, resolution, trigger mode and reconnect policy.
- Add camera health data structures for connection, frame counters, dropped frames and FPS.
- Add a CLI validation tool for camera configuration checks.
- Include camera configuration validation in diagnostic bundles.
- Add tests for valid/invalid camera configs and health calculations.

## Phase 22: Realtime Thread Queue Runtime

Status: complete

- Add bounded latest-frame queues with drop-oldest behavior.
- Add reusable realtime worker threads with timing and error statistics.
- Add default realtime queue layout for capture, inference, measurement and storage stages.
- Add tests for queue overflow, worker forwarding, error isolation and timing stats.
- Update testing documentation.

## Phase 23: Realtime Pipeline Controller Skeleton

Status: complete

- Add a realtime pipeline controller that wires camera capture, inference, measurement, storage and UI queues.
- Support start, stop, join and statistics snapshot.
- Keep controller backend-agnostic so real camera SDK and model inference can be plugged in later.
- Add tests with mock cameras and lightweight handlers.
- Update testing documentation.

## Phase 24: Realtime Offline Source Integration

Status: complete

- Add an image file/folder camera source adapter for realtime simulation.
- Connect recorded image/video sources to the realtime pipeline controller.
- Reuse the existing offline detection pipeline inside realtime measurement workers.
- Add `main.py --no-ui --realtime --source ...` for online-like CLI self-tests.
- Write realtime summary JSON with capture, stage and queue statistics.
- Add tests for image source reading and realtime source processing.
- Update testing documentation.

## Phase 25: Real Inference Backend Adapter Layer

Status: complete

- Add a common segmentor protocol for inference backends.
- Add optional ONNX Runtime segmentation backend.
- Add optional Ultralytics YOLO segmentation backend.
- Add an explicit TensorRT adapter boundary for site-specific deployment.
- Update model loading to select backend from manifest/config and fall back safely.
- Pass model backend, input size and confidence threshold from runtime config into the pipeline.
- Add optional production inference requirements.
- Add backend adapter tests and documentation.

## Phase 26: Industrial Camera Runtime and Health Loop

Status: complete

- Add a managed camera wrapper with reconnect, retry and health tracking.
- Add a camera factory that selects OpenCV, video/network stream, Hikvision or Basler adapters from `CameraConfig`.
- Update industrial SDK placeholders to carry camera configuration and explicit binding messages.
- Include managed camera health in realtime controller snapshots.
- Include camera health in realtime summary JSON when available.
- Add tests for adapter selection, reconnect recovery, fault health and realtime health snapshots.
- Update testing documentation.

## Decisions

- The first implementation will not depend on a real industrial camera or YOLO model.
- Industrial SDK and model deployment are represented by interfaces first, so the codebase can be tested without hardware.
- Millimeter values are only produced when calibration has a positive `pixel_size_mm`.
- Offline pipeline is the bridge before real camera SDK and YOLO deployment: it lets us validate the industrial logic using images or recorded videos.
- Realtime source integration reuses the offline detector as the measurement worker for now; real model inference can replace the pass-through inference stage later.
- Real inference runtime packages stay optional; backend startup failures fall back to the threshold segmentor while preserving model version traceability.
- Camera runtime recovery is implemented around the `BaseCamera` contract so vendor SDK adapters can inherit reconnect and health behavior without duplicating it.
- Default pytest discovery is now limited to source tests so generated output folders do not break local or CI test runs.
- UI source preview uses non-consuming frame reads, preserving frame 1 for actual detection.
- Offline overlay-video export can run in non-persistent mode to avoid duplicate database records during export.
- Realtime storage queues block instead of dropping oldest records so persisted inspection history stays complete.
- Current-state comparison is implemented as a project tool first, not a UI feature.
- Current experiment analysis reuses `run_source(..., persist_records=False)` and writes independent experiment outputs under `output/experiments/<experiment_id>/`.

## Phase 27: Bug and UX Fix Pass

Status: complete

- Fix default pytest discovery so generated output folders are ignored.
- Prevent UI source preview from consuming the first frame.
- Allow overlay-video export without appending duplicate database records.
- Make the realtime storage path preserve historical records instead of dropping oldest items.
- Verify Python UI strings are valid Unicode and avoid unnecessary text churn.

## Phase 28: Current Experiment Comparison Tool MVP

Status: complete

- Add a non-UI experiment config template for normal/current-up/current-down sources.
- Add an offline current-state comparison module that reuses the existing detection pipeline.
- Add a command-line tool for batch current experiment analysis.
- Export `frame_features.csv`, `video_summary.csv`, and `state_summary.csv`.
- Keep experiment runs non-persistent by default so business databases are not polluted.
- Add tests for config loading, validation, CSV output, and CLI execution.

## Phase 29: Current Experiment Tool Enhancement (Phases 3–7)

Status: complete

- Phase 3: Added Markdown report generation (`report.md`) with experiment info, state summary table, state comparison section, key observations, discrimination rules, error list, output file index, and reproducible command recording.
- Phase 4: Added stable interval clipping (`stable_start_s`, `stable_end_s`) and sample-FPS downsampling (`sample_fps`) through the analysis config. Filtering happens post-capture in the `on_frame` callback.
- Phase 5: Extended `frame_features.csv` with multi-pool fields (`pool_count`, `left_right_area_diff_px2`, `area_sliding_variance`, etc.) and brightness metrics (`mean_brightness`, `max_brightness`, `brightness_std`). Added optional `pool_features.csv` export for per-pool-instance rows.
- Phase 6: Added discrimination rule analysis based on normal-state baseline (±2σ range for area, width, height). Auto-generated comparison percentages and suggested `current_up`/`current_down` judgment rules in report.
- Phase 7: Added `run_metadata.json` with software version, input videos, model/calibration/recipe versions. Added `errors.csv` for per-source failure tracking. Added per-source try/except to prevent single-source failure from aborting the entire experiment. Added CLI `--no-report` and `--no-pool-features` flags.
- Fixed matplotlib 3.9+ compatibility: replaced deprecated `labels=` kwarg with `ax.set_xticklabels()`.
- Verification:
  - `python -m py_compile src/analysis/current_experiment.py tools/analyze_current_experiment.py tests/test_current_experiment.py` passed.
  - `pytest tests/test_current_experiment.py -v` passed: 17 tests.
  - `pytest tests/ -q` passed: 117 tests total.
  - `python -m compileall -q src tests main.py tools` passed.

## Errors Encountered

| Error | Attempt | Resolution |
| --- | --- | --- |
| `No module named pytest` | Ran `python -m pytest tests -v` | `pytest` is not installed in the current Python environment. Added `requirements.txt` and `docs/testing.md`; ran direct smoke tests and compile check successfully. |
| Dependency install approval timeout | Requested `python -m pip install -r requirements.txt` | Approval review timed out. Continued with dependency-light smoke checks using installed packages. |
| `No module named pytest` | Re-ran `python -m pytest tests -v` after Phase 8 | Still not installed in active Python. Use `python -m pip install -r requirements.txt` first. |
| `No module named PyQt6` | Checked `python -c "import PyQt6"` after Phase 9 | UI code compiles, but this environment cannot open the PyQt window until dependencies are installed with `python -m pip install -r requirements.txt`. |
| QAction not detected by UI validator | Ran `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` | Fixed validator to treat `<action name="...">` elements as `QAction`. |
| `No module named PyQt5` | Ran `python tools\render_pyqt5_ui.py --output output\exports\pyqt5_ui_snapshot.png` | Added a friendly message telling the user to install `requirements_pyqt5_ui.txt`; snapshot generation remains available when PyQt5 is installed. |
