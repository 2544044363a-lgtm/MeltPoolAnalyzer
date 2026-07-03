# Testing Guide

## 1. Install Dependencies

From the project root:

```powershell
python -m pip install -r requirements.txt
```

If you use a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\activate
python -m pip install -r requirements.txt
```

## 2. Run Unit Tests

```powershell
python -m pytest tests -v
```

With coverage:

```powershell
python -m pytest tests -v --cov=src --cov-report=term --cov-report=html
```

## 3. Run CLI Initialization Test

```powershell
python main.py --no-ui
```

Expected result:

- prints the software version
- creates/initializes `output/database/meltpool.db`
- writes logs under `output/logs/`

## 4. Run Syntax Check

```powershell
python -m compileall -q src tests main.py
```

No output means the Python files compiled successfully.

## 5. Run Offline Video Mode Later

After preparing a video file:

```powershell
python main.py --no-ui --source video/test.mp4 --limit 100 --save-overlays
```

For a single image:

```powershell
python main.py --no-ui --source path\to\frame.png --save-overlays
```

Expected result:

- prints processed frame count and GOOD/WARNING/NG status counts
- writes detection rows to `output/database/meltpool.db`
- optionally writes annotated overlays to `output/screenshots/`

## 6. Current Verification Result

Current environment note:

- `python main.py --no-ui` passed.
- core smoke tests passed.
- `compileall` passed.
- `pytest` was not installed in the active Python environment, so formal pytest execution requires dependency installation first.

## 7. Smoke Test Without pytest

If pytest is not installed yet, this checks the offline end-to-end pipeline with a synthetic image:

```powershell
python -c "import cv2, numpy as np; img=np.zeros((120,160,3), dtype=np.uint8); img[50:75,70:110]=255; cv2.imwrite('output/synthetic_meltpool.png', img)"
python main.py --no-ui --source output/synthetic_meltpool.png --save-overlays
```

You should see:

- `Processed frames: 1`
- `Saved records: 1`
- a database at `output/database/meltpool.db`
- an overlay image under `output/screenshots/`

## 8. Batch Image Folder Test

Recommended folder:

```text
data\test_images\
```

Put `.png`, `.jpg`, `.jpeg`, `.bmp`, `.tif`, or `.tiff` files there, then run:

```powershell
python main.py --no-ui --source data\test_images --save-overlays --export-csv output\exports\records.csv --diagnostics
```

Expected outputs:

- database records in `output\database\meltpool.db`
- annotated images in `output\screenshots\`
- summary JSON in `output\exports\offline_summary_*.json`
- CSV export at `output\exports\records.csv`
- diagnostic bundle at `output\exports\diagnostic_bundle.zip`

## 9. UI Live Detection Test

Install UI dependencies first:

```powershell
python -m pip install -r requirements.txt
```

Run the desktop UI against the default `data\test_images` folder:

```powershell
python main.py
```

Run the UI against a specific image folder:

```powershell
python main.py --source data\test_images
```

Run the UI against one image or one video:

```powershell
python main.py --source data\test_images\100444.jpg
python main.py --source data\test_videos\test.mp4
```

Expected UI behavior:

- the `实时检测` tab opens
- click `开始检测` to play through the image folder or video
- click `单帧` to process one frame at a time
- the image panel shows red Mask overlay and status text
- the right panel updates status, frame number, width, height, area, deviation and confidence
- detection records are written to `output\database\meltpool.db`

## 10. Qt Designer UI Test

The main window layout is stored here:

```text
src\ui\forms\meltpool_main_window.ui
```

You can open it with Qt Designer to inspect or adjust the layout.

Run the Designer-based UI:

```powershell
python main.py --source data\test_images
```

Expected behavior:

- the window resembles the reference screenshot
- top buttons show `打开相机`, `开始检测`, `结束检测`, `关闭相机`
- left panel shows width/height/area setting and current values
- right panel shows the detection image with overlay
- bottom panel shows weld center, melt pool center and deviation
- `保存结果` exports a CSV and creates a diagnostic bundle

## 11. PyQt5 UI-Only Handoff Test

The standalone PyQt5 UI-only template is here:

```text
ui_pyqt5\
```

Validate the `.ui` file without installing PyQt5:

```powershell
python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json
```

Preview the UI:

```powershell
python -m pip install -r requirements_pyqt5_ui.txt
python ui_pyqt5\mainwindow.py
```

This PyQt5 preview does not implement business logic. It only loads the industrial UI template.

The preview includes placeholder signal slots for buttons and menus. They only show status messages or placeholder dialogs.

Mock dynamic preview:

```powershell
python ui_pyqt5\mainwindow.py --mock
```

This cycles through GOOD/WARNING/NG sample display states without any camera or detection logic.

## 12. PyQt5 UI Regression Tests

These tests protect the `.ui` file, objectName contract and display state model:

```powershell
python -m pytest tests\test_pyqt5_ui_contract.py -v
```

The test file contains one optional PyQt5 window smoke test. If PyQt5 is not installed, that part returns without opening a window; the XML/objectName/display-state tests still run.

Without pytest, run the core validator directly:

```powershell
python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json
```

## 13. PyQt5 UI Visual Snapshot

Render the PyQt5 UI to a PNG without opening a visible window:

```powershell
python tools\render_pyqt5_ui.py --output output\exports\pyqt5_ui_snapshot.png
```

Render a mock WARNING state:

```powershell
python tools\render_pyqt5_ui.py --mock --output output\exports\pyqt5_ui_snapshot_mock.png
```

Expected output:

- PNG snapshot in `output\exports\`
- no camera access
- no detection
- no database writes

Optional pytest check:

```powershell
python -m pytest tests\test_pyqt5_ui_snapshot.py -v
```

## 14. PyQt5 UI Handoff Package

Create a standalone UI-only package for handoff or archive:

```powershell
python tools\package_pyqt5_ui.py --output output\exports\pyqt5_ui_handoff.zip
```

Expected outputs:

- `output\exports\pyqt5_ui_handoff.zip`
- `output\exports\pyqt5_ui_handoff.manifest.json`

The package contains:

- `ui_pyqt5/mainwindow.ui`
- `ui_pyqt5/mainwindow.py`
- `ui_pyqt5/display_state.py`
- `ui_pyqt5/theme.qss`
- `ui_pyqt5/object_names.json`
- UI design and signal-contract docs
- validation and snapshot helper scripts

Package test:

```powershell
python -m pytest tests\test_pyqt5_ui_package.py -v
```

## 15. PyQt5 UI Theme Check

The PyQt5 UI uses an external QSS theme:

```text
ui_pyqt5\theme.qss
```

Run the theme regression test:

```powershell
python -m pytest tests\test_pyqt5_ui_theme.py -v
```

Expected result:

- `theme.qss` contains the required industrial selectors
- `mainwindow.ui` does not embed a large global stylesheet
- `mainwindow.py` loads the external theme at startup

## 16. Model Manifest Validation

Validate the example model manifest in development mode:

```powershell
python tools\validate_model_manifest.py models\manifest.example.json
```

Expected result:

- prints model id, version, backend and task
- passes even if the referenced model file is not present
- shows a warning for the missing model file

For factory handoff, require actual model files:

```powershell
python tools\validate_model_manifest.py models\current\manifest.json --require-files
```

Expected result:

- every referenced model file exists
- file size matches `size_bytes`
- file hash matches `sha256`

Regression test:

```powershell
python -m pytest tests\test_model_manifest.py -v
```

## 17. Calibration Validation

Validate the runtime calibration file:

```powershell
python tools\validate_calibration.py config\calibration.json
```

Expected result:

- prints calibration version, camera id and weld-line version
- passes with warnings if metric scale or distortion parameters are not configured
- fails if weld-line points are invalid or calibration values are malformed

Regression test:

```powershell
python -m pytest tests\test_calibration_manifest.py -v
```

## 18. Camera Configuration Validation

Validate the runtime camera configuration:

```powershell
python tools\validate_camera_config.py config\camera_config.json
```

Expected result:

- prints camera id, driver, source, resolution and FPS
- passes when camera parameters are internally valid
- warns when a configured industrial SDK requires vendor runtime support

Regression test:

```powershell
python -m pytest tests\test_camera_config.py -v
```

The diagnostic bundle also includes:

```text
diagnostics/camera_config_validation.json
```

## 19. Realtime Runtime Queue Test

Run the realtime queue and worker tests:

```powershell
python -m pytest tests\test_realtime_runtime.py -v
```

Expected result:

- bounded queues drop old frames when full
- worker threads process and forward items
- worker exceptions are isolated and counted
- default queue limits match the realtime plan

## 20. Realtime Pipeline Controller Test

Run the realtime controller tests:

```powershell
python -m pytest tests\test_realtime_controller.py -v
```

Expected result:

- mock camera frames flow through capture, inference, measurement and storage stages
- measurement results are available for UI consumption
- capture errors are counted without crashing the controller
- start/stop/join lifecycle is stable

## 21. Realtime Source Pipeline Test

Run recorded images or video through the realtime queue/controller path:

```powershell
python main.py --no-ui --realtime --source data\test_images --limit 3 --save-overlays
```

Expected result:

- frames are captured through a `BaseCamera` source adapter
- inference, measurement and storage workers all report processed frames
- detection records are written to `output\database\meltpool.db`
- realtime summary JSON is written to `output\exports\realtime_summary_*.json`

Regression tests:

```powershell
python -m pytest tests\test_image_folder_source.py tests\test_realtime_pipeline.py -v
```

## 22. Inference Backend Adapter Test

The default project still works without real AI runtime packages. To test the backend adapter contract:

```powershell
python -m pytest tests\test_inference_backends.py -v
```

Expected result:

- ONNX Runtime adapter can parse a segmentation mask output
- model loader selects ONNX when a valid ONNX manifest and runtime are available
- model loader falls back to the threshold segmentor when the requested backend is unavailable

Optional production inference dependencies:

```powershell
python -m pip install -r requirements_inference.txt
```

## 23. Camera Runtime and Reconnect Test

Run camera factory, reconnect and health-state tests:

```powershell
python -m pytest tests\test_camera_runtime.py -v
```

Expected result:

- camera factory selects the correct adapter from `CameraConfig.driver`
- transient frame-grab failures trigger reconnect and retry
- repeated failures move camera health to `FAULT`
- realtime controller snapshots include managed camera health

The production camera factory entrypoint is:

```python
from src.camera.factory import create_camera_from_config_file

camera = create_camera_from_config_file("config/camera_config.json")
```
