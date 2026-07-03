# Findings

## Project State

- The repository initially contained `CLAUDE.md`, the technical plan markdown, and a screenshot only.
- No source code, tests, configs, or package structure existed before this implementation pass.
- 2026-06-30 audit found five priority issues: default pytest scans `output/pytest_tmp`, user-facing UI strings contain mojibake, export video generation appends duplicate DB records, realtime storage uses drop-oldest queue semantics, and source preview consumes the first frame.

## CLAUDE.md Requirements

- Python 3.11, PyQt6, OpenCV, NumPy, SciPy, SQLite, logging, psutil, pynvml, Nuitka.
- Industrial architecture requires separate layers for camera, preprocessing, inference, measurement, stability/anomaly analysis, judgment, data, utils, and UI.
- Camera access must use an adapter pattern and must not assume OpenCV compatibility.
- Measurement values in millimeters require calibration; otherwise only pixel values should be trusted.
- Each detection record should carry model, calibration, recipe, and software version for traceability.
