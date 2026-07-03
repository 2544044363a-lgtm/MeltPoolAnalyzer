# Progress

## 2026-06-18

- Read `CLAUDE.md` and confirmed project is in planning-only state.
- Created project directories for source, tests, configs, docs, models, calibrations, data, and runtime output.
- Initialized persistent planning files: `task_plan.md`, `findings.md`, and `progress.md`.
- Implemented phase 1 scaffold: `main.py`, package metadata, config templates, docs and runtime directories.
- Implemented phase 2 core algorithms: rotated-rectangle geometry measurement, point-to-line weld deviation, moving filters, stability analysis, anomaly detection and rule engine.
- Implemented phase 3 infrastructure: SQLite schema/helper, logging setup, CSV export, JSON config helper, performance monitor and diagnostic bundle creator.
- Implemented phase 4 interfaces: BaseCamera, OpenCV/video fallback, industrial SDK placeholders, segmentor interface and threshold fallback.
- Implemented phase 5 minimal PyQt6 UI shell with CLI fallback.
- Implemented phase 6 pytest tests and testing documentation.
- Verification:
  - `python main.py --no-ui` passed.
  - Direct geometry/deviation smoke test passed.
  - Direct stability/anomaly/database/monitor smoke tests passed.
  - `python -m compileall -q src tests main.py` passed.
  - `python -m pytest tests -v` could not run because `pytest` is not installed in the current environment.

## Phase 7 Update

- Added `src/pipeline/offline.py` to connect preprocessing, segmentation, mask postprocessing, geometry measurement, weld deviation, anomaly detection, stability analysis, rule judgment and SQLite persistence.
- Updated `main.py`:
  - `--source` now processes image/video sources in `--no-ui` mode.
  - `--limit` limits processed video frames.
  - `--save-overlays` writes annotated visual outputs.
- Added `tests/test_offline_pipeline.py`.
- Updated `docs/testing.md` with image/video offline commands and no-pytest smoke test instructions.
- Verification:
  - `python -m compileall -q src tests main.py` passed.
  - Generated `output/synthetic_meltpool.png`.
  - `python main.py --no-ui --source output/synthetic_meltpool.png --save-overlays` passed.
  - Latest offline result: `Processed frames: 1`, `Saved records: 1`, `Status counts: {'GOOD': 1}`.

## Phase 8 Update

- Added batch directory input support to `src/pipeline/offline.py`.
- Added per-run offline summary JSON under `output/exports/offline_summary_*.json`.
- Added CLI options:
  - `--export-csv output\exports\records.csv`
  - `--diagnostics`
- Added `tests/test_batch_offline.py`.
- Updated `docs/testing.md` with `data\test_images` batch test instructions.
- Verification:
  - Created synthetic images under `data\test_images`.
  - `python -m compileall -q src tests main.py` passed.
  - `python main.py --no-ui --source data\test_images --save-overlays --export-csv output\exports\records.csv --diagnostics` passed.
  - Batch result: `Processed frames: 3`, `Saved records: 3`, `Status counts: {'GOOD': 1, 'NG': 2}`.
  - Outputs generated: SQLite database, overlays, CSV export, summary JSON and diagnostic bundle.
  - `python -m pytest tests -v` still cannot run because pytest is not installed in the active Python environment.

## Phase 9 Update

- Added `src/ui/live_view.py`.
- Replaced the placeholder UI with a tabbed PyQt6 main window in `src/ui/main_window.py`.
- The `实时检测` tab can:
  - load one image, an image directory, or a video source
  - start/stop processing
  - step one frame at a time
  - display red Mask overlays
  - display status, frame number, width, height, area, deviation, confidence and judgment message
  - write detection records to SQLite through the existing pipeline
- Updated `main.py` to pass the database path into the UI.
- Updated `docs/testing.md` with UI testing commands.
- Verification:
  - `python -m compileall -q src tests main.py` passed.
  - `python main.py --no-ui` passed.
  - `python main.py --no-ui --source data\test_images --limit 2 --export-csv output\exports\ui_stage_records.csv` passed.
  - `python -c "import PyQt6"` failed because PyQt6 is not installed in the active Python environment, so the actual UI window requires dependency installation first.

## Phase 10 Update

- Added `docs/ui_analysis.md` based on `ScreenShot_2026-06-18_103927_488.png`.
- Added Qt Designer form `src/ui/forms/meltpool_main_window.ui`.
- Refactored `src/ui/main_window.py` to load the Designer form with `PyQt6.uic.loadUi`.
- Connected Designer widgets to the existing detection pipeline:
  - `btnOpenCamera`
  - `btnStartDetection`
  - `btnStopDetection`
  - `btnCloseCamera`
  - `btnSaveResult`
  - menu actions for opening source, saving result and exit
- The Designer UI follows the screenshot structure:
  - top title and main action buttons
  - left measurement/status panel
  - right black video panel
  - bottom weld deviation and save controls
- Verification:
  - `python -m compileall -q src tests main.py` passed.
  - XML parse check for `src\ui\forms\meltpool_main_window.ui` passed.
  - `python main.py --no-ui --source data\test_images --limit 2 --export-csv output\exports\designer_ui_records.csv` passed.
  - Full visual UI launch still requires installing PyQt6 in the active environment.

## Phase 11 Update

- Added `docs/pyqt5_ui_design.md`.
- Added standalone PyQt5 Designer file `ui_pyqt5/mainwindow.ui`.
- Added standalone PyQt5 UI loader `ui_pyqt5/mainwindow.py`.
- The PyQt5 files intentionally do not implement camera, detection, database, export or any other business logic.
- Verification:
  - XML parse check for `ui_pyqt5\mainwindow.ui` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py` passed.

## Phase 12 Update

- Added `ui_pyqt5/README.md`.
- Added `ui_pyqt5/object_names.json`.
- Added `requirements_pyqt5_ui.txt`.
- Added `tools/validate_qt_ui.py`, a standard-library UI validator that checks:
  - XML validity
  - required widget/action objectNames
  - prefix naming rules
  - generic Qt Designer names
- Updated `docs/testing.md` with PyQt5 UI-only validation and preview commands.
- Verification:
  - First validator run missed QAction entries because Qt `.ui` action tags do not carry a `class` attribute.
  - Fixed the validator to map `<action name="...">` to `QAction`.
  - `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py tools\validate_qt_ui.py` passed.

## Phase 13 Update

- Added `docs/pyqt5_ui_signal_contract.md`.
- Updated `ui_pyqt5/mainwindow.py` with placeholder signal-slot wiring for:
  - main action buttons
  - file/config menu actions
  - status lamp updates
  - sample value reset helper
- No business logic was added; slots only update the status bar, status lamp, video label text, or show placeholder dialogs.
- Updated `ui_pyqt5/README.md` and `docs/testing.md`.
- Verification:
  - `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py tools\validate_qt_ui.py` passed.
  - `python -m compileall -q src tests main.py` passed.

## Phase 14 Update

- Added `ui_pyqt5/display_state.py`.
- Added `UiDisplayState` and deterministic `sample_states()`.
- Added `MainWindow.apply_display_state(state)` in `ui_pyqt5/mainwindow.py`.
- Added `python ui_pyqt5\mainwindow.py --mock` mode for UI-only dynamic preview.
- Added `docs/pyqt5_ui_display_state.md`.
- Updated `docs/pyqt5_ui_signal_contract.md`, `ui_pyqt5/README.md`, and `docs/testing.md`.
- Verification:
  - `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py ui_pyqt5\display_state.py tools\validate_qt_ui.py` passed.
  - `python -m compileall -q src tests main.py` passed.

## Phase 15 Update

- Added `tests/test_pyqt5_ui_contract.py`.
- Tests cover:
  - Qt Designer objectName contract through `tools/validate_qt_ui.py`
  - required top-level UI regions
  - deterministic `UiDisplayState` sample states
  - optional PyQt5 main window smoke import when PyQt5 is installed
- Updated `docs/testing.md`.
- Verification:
  - `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py ui_pyqt5\display_state.py tools\validate_qt_ui.py tests\test_pyqt5_ui_contract.py` passed.
  - `python -m compileall -q src tests main.py` passed.
  - `python -m pytest tests\test_pyqt5_ui_contract.py -v` passed: 4 tests.
  - `python -m pytest tests -v` passed: 15 tests.

## Phase 16 Update

- Added `tools/render_pyqt5_ui.py`.
- Added `tests/test_pyqt5_ui_snapshot.py`.
- Updated `docs/testing.md` with visual snapshot commands.
- The renderer supports:
  - normal snapshot
  - mock display state snapshot
  - custom width and height
  - offscreen rendering through `QT_QPA_PLATFORM=offscreen`
- Verification:
  - `python tools\render_pyqt5_ui.py --output output\exports\pyqt5_ui_snapshot.png` now exits with a friendly PyQt5 install message because PyQt5 is not installed in the active environment.
  - `python -m pytest tests\test_pyqt5_ui_snapshot.py -v` passed.
  - `python -m py_compile tools\render_pyqt5_ui.py tests\test_pyqt5_ui_snapshot.py` passed.
  - `python -m pytest tests -v` passed: 16 tests.

## Phase 17 Update

- Added `tools/package_pyqt5_ui.py`.
- Added `tests/test_pyqt5_ui_package.py`.
- Updated `docs/testing.md`.
- Adjusted wording per user direction: no review flow; this is a handoff/archive package only.
- Generated:
  - `output\exports\pyqt5_ui_handoff.zip`
  - `output\exports\pyqt5_ui_handoff.manifest.json`
- Verification:
  - `python tools\package_pyqt5_ui.py --output output\exports\pyqt5_ui_handoff.zip` passed.
  - `python -m py_compile tools\package_pyqt5_ui.py tests\test_pyqt5_ui_package.py` passed.
  - `python -m pytest tests\test_pyqt5_ui_package.py -v` passed.
  - `python -m pytest tests -v` passed: 17 tests.

## Phase 18 Update

- Added `ui_pyqt5/theme.qss` as the external industrial QSS theme.
- Removed the large global stylesheet from `ui_pyqt5/mainwindow.ui` so Qt Designer remains focused on layout structure.
- Updated `ui_pyqt5/mainwindow.py` to load `theme.qss` at startup.
- Included `theme.qss` in `tools/package_pyqt5_ui.py` and regenerated:
  - `output\exports\pyqt5_ui_handoff.zip`
  - `output\exports\pyqt5_ui_handoff.manifest.json`
- Added `tests/test_pyqt5_ui_theme.py` to protect required selectors, external theme loading and style/layout separation.
- Updated `ui_pyqt5/README.md` and `docs/testing.md` with theme usage and testing instructions.
- Verification:
  - `python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json` passed.
  - `python -m py_compile ui_pyqt5\mainwindow.py ui_pyqt5\display_state.py tools\package_pyqt5_ui.py tests\test_pyqt5_ui_theme.py` passed.
  - `python -m pytest tests\test_pyqt5_ui_theme.py -v` passed: 3 tests.
  - `python tools\package_pyqt5_ui.py --output output\exports\pyqt5_ui_handoff.zip` passed.
  - `python -m pytest tests\test_pyqt5_ui_package.py -v` passed.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 20 tests.

## Phase 19 Update

- Added `src/inference/model_manifest.py` with:
  - `ModelManifest`
  - `ModelFile`
  - `ManifestValidationResult`
  - manifest loading, validation and SHA256 calculation
- Added `models/manifest.example.json` as the standard model handoff template.
- Added `tools/validate_model_manifest.py` for model manifest checks.
- Updated `src/inference/model_loader.py` so manifest `model_version` can drive runtime traceability even before real YOLO/ONNX/TensorRT integration.
- Updated `src/pipeline/offline.py` so detection records use the segmentor's actual `model_version`.
- Updated `config/model_config.json` with `model_manifest_path`.
- Rewrote `models/README.md` with industrial model layout, required fields, validation commands and runtime configuration notes.
- Updated `docs/testing.md` with model manifest validation instructions.
- Added `tests/test_model_manifest.py`.
- Verification:
  - `python tools\validate_model_manifest.py models\manifest.example.json` passed with an expected warning for missing example `.onnx` file.
  - `python -m py_compile src\inference\model_manifest.py src\inference\model_loader.py tools\validate_model_manifest.py tests\test_model_manifest.py` passed.
  - `python -m pytest tests\test_model_manifest.py -v` passed: 3 tests.
  - `python main.py --no-ui --source data\test_images --limit 1 --export-csv output\exports\model_manifest_records.csv` passed.
  - `python -m pytest tests\test_offline_pipeline.py tests\test_batch_offline.py -v` passed.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 23 tests.

## Phase 20 Update

- Added `src/preprocessing/calibration_manifest.py` with:
  - `CalibrationManifest`
  - `ImageSize`
  - `CalibrationValidationResult`
  - calibration loading, validation and runtime conversion helpers
- Added `tools/validate_calibration.py` for calibration handoff checks.
- Expanded `config/calibration.json` and `calibrations/default_calibration.json` with:
  - camera id/model
  - lens model
  - working distance
  - image size
  - weld-line version
  - operator, creation time and notes
- Added `calibrations/README.md` and `calibrations/history/README.md`.
- Updated `src/pipeline/offline.py` so runtime calibration is loaded through the calibration manifest helper.
- Updated `docs/testing.md` with calibration validation commands.
- Added `tests/test_calibration_manifest.py`.
- Verification:
  - `python tools\validate_calibration.py config\calibration.json` passed with expected warnings because metric scale and distortion are not configured yet.
  - `python tools\validate_calibration.py calibrations\default_calibration.json` passed with expected warnings.
  - `python -m py_compile src\preprocessing\calibration_manifest.py tools\validate_calibration.py tests\test_calibration_manifest.py` passed.
  - `python -m pytest tests\test_calibration_manifest.py -v` passed: 4 tests.
  - `python main.py --no-ui --source data\test_images --limit 1 --export-csv output\exports\calibration_manifest_records.csv` passed.
  - `python -m pytest tests\test_offline_pipeline.py tests\test_batch_offline.py -v` passed.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 27 tests.

## Phase 21 Update

- Added `src/camera/config.py` with:
  - `CameraConfig`
  - `CameraConfigValidationResult`
  - camera configuration loading and validation
- Added `src/camera/health.py` with:
  - `CameraConnectionState`
  - `CameraHealth`
  - `CameraHealthThresholds`
  - health evaluation for FPS degradation, dropped frames, empty frames and consecutive failures
- Added `tools/validate_camera_config.py`.
- Expanded `config/camera_config.json` with reconnect and frame timeout fields.
- Updated `src/utils/diagnostics.py` so diagnostic bundles include `diagnostics/camera_config_validation.json`.
- Updated `docs/testing.md` with camera configuration validation instructions.
- Added `tests/test_camera_config.py`.
- Verification:
  - `python tools\validate_camera_config.py config\camera_config.json` passed.
  - `python -m py_compile src\camera\config.py src\camera\health.py tools\validate_camera_config.py tests\test_camera_config.py src\utils\diagnostics.py` passed.
  - `python -m pytest tests\test_camera_config.py -v` passed: 5 tests.
  - `python main.py --no-ui --diagnostics` passed and generated `output\exports\diagnostic_bundle.zip`.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests\test_camera_config.py tests\test_monitor.py -v` passed.
  - Diagnostic bundle contains `diagnostics/camera_config_validation.json`.
  - `python -m pytest tests -v` passed: 32 tests.

## Phase 22 Update

- Added `src/runtime/realtime.py` with:
  - `BoundedLatestQueue`
  - `QueueStats`
  - `RealtimeWorker`
  - `StageTiming`
  - `RealtimeQueueLayout`
  - `create_default_realtime_queues()`
- Added `src/runtime/__init__.py`.
- Added `tests/test_realtime_runtime.py`.
- Updated `docs/testing.md` with realtime runtime test instructions.
- The realtime runtime now supports:
  - bounded queues
  - drop-oldest behavior when queues are full
  - worker thread start/stop/join
  - per-stage processed/error/timing statistics
  - exception isolation inside worker threads
  - default queue limits for capture, inference, measurement, storage and UI update paths
- Verification:
  - `python -m py_compile src\runtime\realtime.py tests\test_realtime_runtime.py` passed.
  - `python -m pytest tests\test_realtime_runtime.py -v` passed: 5 tests.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 37 tests.

## Phase 23 Update

- Added `src/runtime/controller.py` with:
  - `RealtimePipelineController`
  - `RealtimePipelineSnapshot`
  - `CaptureTiming`
- Added `tests/test_realtime_controller.py`.
- Updated `docs/testing.md` with realtime controller test instructions.
- The realtime controller now supports:
  - camera open/close lifecycle
  - capture thread
  - inference worker
  - measurement worker
  - storage worker
  - measurement-to-UI result queue
  - start/stop/join lifecycle
  - capture error counting and recovery
  - statistics snapshot across capture, stage timings and queues
- Verification:
  - `python -m py_compile src\runtime\controller.py tests\test_realtime_controller.py` passed.
  - `python -m pytest tests\test_realtime_controller.py -v` passed: 4 tests.
  - `python -m pytest tests\test_realtime_runtime.py tests\test_realtime_controller.py -v` passed: 9 tests.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 41 tests.

## Phase 24 Update

- Adjusted `src/runtime/controller.py` so normal completion drains inference, measurement and storage workers in order after capture ends.
- Added `src/camera/image_folder_source.py`:
  - reads one image file or a sorted image directory through the `BaseCamera` contract
  - emits `CameraFrame` objects with frame numbers and timestamps
- Added `src/pipeline/realtime.py`:
  - selects `ImageFolderSource` for images/folders and `VideoSource` for video/camera sources
  - runs recorded sources through `RealtimePipelineController`
  - reuses `OfflineDetectionPipeline.process_frame()` inside the realtime measurement stage
  - collects status counts and writes `output\exports\realtime_summary_*.json`
- Updated `main.py` with:
  - `--realtime`
  - `python main.py --no-ui --realtime --source ...`
- Added:
  - `tests/test_image_folder_source.py`
  - `tests/test_realtime_pipeline.py`
- Updated `docs/testing.md` with realtime source pipeline commands.
- Verification:
  - `python -m py_compile src\runtime\controller.py src\camera\image_folder_source.py src\pipeline\realtime.py tests\test_image_folder_source.py tests\test_realtime_pipeline.py main.py` passed.
  - `python -m pytest tests\test_realtime_controller.py -v` passed: 4 tests.
  - `python -m pytest tests\test_image_folder_source.py tests\test_realtime_pipeline.py -v` passed: 4 tests.
  - `python main.py --no-ui --realtime --source data\test_images --limit 2 --save-overlays --export-csv output\exports\realtime_records.csv` passed.
  - CLI realtime result: captured 2 frames, processed 2 frames, saved 2 records, status counts `{'GOOD': 1, 'NG': 1}`.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 45 tests.

## Phase 25 Update

- Added `Segmentor` protocol to `src/inference/segmentor.py`.
- Added `src/inference/backends.py` with:
  - `InferenceBackendUnavailable`
  - `OnnxRuntimeSegmentor`
  - `UltralyticsYoloSegmentor`
  - `TensorRTSegmentor` explicit deployment boundary
- Updated `src/inference/model_loader.py`:
  - reads backend, input size and model version from manifest/config
  - selects ONNX, YOLO or TensorRT adapters when available
  - falls back to `ThresholdSegmentor` when dependency/model/runtime is unavailable
- Updated `src/pipeline/offline.py`:
  - `PipelineConfig` now carries model backend, input size and confidence threshold
  - runtime config values are passed into `load_segmentor()`
- Added `requirements_inference.txt` for optional production inference dependencies.
- Updated `models/README.md` and `docs/testing.md`.
- Added `tests/test_inference_backends.py`.
- Verification:
  - `python -m py_compile src\inference\segmentor.py src\inference\backends.py src\inference\model_loader.py src\pipeline\offline.py tests\test_inference_backends.py` passed.
  - `python -m pytest tests\test_inference_backends.py -v` passed: 3 tests.
  - `python -m pytest tests\test_model_manifest.py tests\test_offline_pipeline.py tests\test_realtime_pipeline.py -v` passed: 6 tests.
  - `python main.py --no-ui --source data\test_images --limit 1 --export-csv output\exports\backend_records.csv` passed.
  - `python main.py --no-ui --realtime --source data\test_images --limit 1` passed.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 48 tests.

## Phase 26 Update

- Added `src/camera/runtime.py`:
  - `ManagedCamera`
  - reconnect and retry around any `BaseCamera`
  - received/dropped/empty frame counters
  - measured FPS and health-state output
- Added `src/camera/factory.py`:
  - `create_camera_from_config()`
  - `create_camera_from_config_file()`
  - `create_raw_camera_from_config()`
- Updated industrial SDK placeholders:
  - `src/camera/hikvision_camera.py`
  - `src/camera/basler_camera.py`
- Updated `src/runtime/controller.py` so `RealtimePipelineSnapshot` includes optional `camera_health`.
- Updated `src/pipeline/realtime.py` so realtime summary JSON includes camera health when available.
- Added `tests/test_camera_runtime.py`.
- Updated `docs/testing.md` with camera runtime/reconnect test commands.
- Verification:
  - `python -m py_compile src\camera\runtime.py src\camera\factory.py src\camera\hikvision_camera.py src\camera\basler_camera.py src\runtime\controller.py src\pipeline\realtime.py tests\test_camera_runtime.py` passed.
  - First run of `tests\test_camera_runtime.py` found a test setup issue where a newly created fake camera failed on every reconnect; adjusted the test to use one camera instance for single transient-failure recovery.
  - `python -m pytest tests\test_camera_runtime.py -v` passed: 4 tests.
  - `python -m pytest tests\test_camera_config.py tests\test_realtime_controller.py -v` passed: 9 tests.
  - `python -m pytest tests\test_realtime_pipeline.py -v` passed: 2 tests.
  - `python main.py --no-ui --realtime --source data\test_images --limit 1` passed.
  - `python -m compileall -q src tests main.py ui_pyqt5 tools` passed.
  - `python -m pytest tests -v` passed: 52 tests.

## Phase 27 Update

- Started a targeted bug/UX fix pass based on the 2026-06-30 audit.
- Added `pytest.ini` so default `pytest` only discovers `tests` and ignores generated output/data/model folders.
- Added `FrameSource.preview_frame()` and updated both PyQt UI paths to preview without consuming frame 1.
- Added `persist_records` to `OfflineDetectionPipeline` and `run_source()`; UI video export now renders overlays with `persist_records=False`.
- Updated realtime queue behavior so storage uses `drop_oldest=False` while capture/UI paths keep latest-frame semantics.
- Checked Python UI strings via UTF-8 reading; visible Python strings are valid Unicode, so no broad text rewrite was needed.
- Added regression coverage:
  - storage queue waits instead of dropping records;
  - realtime storage queue reports no dropped records;
  - offline export can render video without database writes;
  - UI frame preview does not advance single-image or folder sources.
- Verification:
  - `python -m py_compile src\runtime\realtime.py src\pipeline\offline.py src\ui\live_view.py src\ui\main_window.py tests\test_realtime_runtime.py tests\test_realtime_pipeline.py tests\test_offline_pipeline.py tests\test_ui_frame_source.py` passed.
  - `pytest tests\test_realtime_runtime.py tests\test_realtime_pipeline.py tests\test_offline_pipeline.py tests\test_ui_frame_source.py -q` passed: 13 tests.
  - `pytest -q` passed: 100 tests.
  - `python main.py --no-ui --source data\test_images --limit 1 --export-video output\exports\phase27_smoke.mp4 --export-csv output\exports\phase27_records.csv` passed.
  - `python main.py --no-ui --realtime --source data\test_images --limit 1` passed.

## Current Experiment Tool Planning

- Created `docs/current_experiment_tool_plan.md` for a non-UI current-state melt-pool comparison tool.
- The plan separates MVP delivery from later enhancements:
  - MVP: config template, batch processing, frame features CSV, video/state summaries, command-line tool and tests.
  - Enhancements: plots, Markdown report, stable interval clipping, sampling FPS, brightness metrics, multi-pool output, rule-based state comparison and optional classification.

## Phase 28 Update

- Implemented the MVP current-state comparison tool without UI integration.
- Added `config/current_experiment.example.json`.
- Added `src/analysis/current_experiment.py` with:
  - experiment config loading and validation;
  - source discovery for `normal`, `current_up`, and `current_down`;
  - batch reuse of the existing offline pipeline with `persist_records=False`;
  - `frame_features.csv`, `video_summary.csv`, and `state_summary.csv` export.
- Added `tools/analyze_current_experiment.py` as the command-line entry point.
- Added `tests/test_current_experiment.py` covering config loading, missing-state validation, CSV output, and CLI execution.
- Verification:
  - `python -m py_compile src\analysis\current_experiment.py tools\analyze_current_experiment.py tests\test_current_experiment.py` passed.
  - `pytest tests\test_current_experiment.py -q` passed: 4 tests.
  - `pytest -q` passed: 104 tests.

## Phase 29 Update (2026-06-30)

- Enhanced the current experiment comparison tool with Phases 3–7 from the plan document.
- Phase 3 — Markdown report:
  - Added `_generate_markdown_report()` producing a comprehensive `report.md`.
  - Sections: experiment info, data overview, 3-state summary table, state comparison with percentage changes, key observations, discrimination rules, figures, error list, output file index, and reproducible command.
  - Auto-generated statistical conclusions (e.g. "相较正常状态，current_up 的平均熔池面积增加 X%").
- Phase 4 — Stable interval & sampling:
  - Added `stable_start_s` / `stable_end_s` time-range filtering in `on_frame` callback.
  - Added `sample_fps` downsampling (e.g. 30fps → 10fps by taking every 3rd frame).
  - Added `_limit_rows_per_source()` for post-sampling frame count enforcement.
- Phase 5 — Multi-pool & brightness metrics:
  - Extended `FRAME_FEATURE_FIELDS` with `pool_count`, `area_mm2`, `width_mm`, `height_mm`, `perimeter_px`, `circularity`, `angle_deg`, `mean_brightness`, `max_brightness`, `brightness_std`, `no_detection_flag`, `left_right_area_diff_px2`, `left_right_area_diff_mm2`, `area_sliding_variance`, `area_fluctuation_percent`.
  - Added `POOL_FEATURE_FIELDS` and optional `pool_features.csv` export (one row per `PoolInstance` per frame).
  - Extended `SUMMARY_FIELDS` with `pool_count_mean`, `mean_brightness_mean`, `perimeter_mean`, `circularity_mean`, `left_right_area_diff_abs_mean`.
- Phase 6 — Discrimination rules:
  - Calculates normal-state baseline (±2σ range for area, width, height).
  - Auto-generates comparison percentages for `current_up`/`current_down` vs `normal`.
  - Outputs suggested judgment rules in report.md (e.g. "若 area_mean > normal_area_mean + 2σ，可判定为电流偏大倾向").
- Phase 7 — Engineering enhancements:
  - Added `_write_run_metadata()` producing `run_metadata.json` with software version, input videos, model/calibration/recipe versions, and analysis parameters.
  - Added `errors.csv` export for per-source failure tracking with error type and message.
  - Added per-source try/except so a single source failure doesn't abort the entire experiment.
  - Report includes error list section and reproducible CLI command.
  - CLI: added `--no-report` and `--no-pool-features` flags.
- Fixed matplotlib 3.9+ compatibility: replaced deprecated `labels=` in `ax.boxplot()` with `ax.set_xticklabels()`.
- Verification:
  - `python -m py_compile src\analysis\current_experiment.py tools\analyze_current_experiment.py tests\test_current_experiment.py` passed.
  - `pytest tests\test_current_experiment.py -v` passed: 17 tests (up from 4).
  - `pytest tests/ -q` passed: 117 tests total (up from 104).
  - `python -m compileall -q src tests main.py tools` passed.
