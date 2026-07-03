# Architecture

This implementation follows `CLAUDE.md` as a phased industrial project.

Phase 1 focuses on a testable core:

- camera interfaces without hardware lock-in
- geometry measurement from masks
- weld line deviation calculation
- stability and anomaly analysis
- rule-based judgment
- SQLite traceability
- performance monitor and diagnostics

Real industrial camera SDKs and YOLO/ONNX/TensorRT deployment are intentionally behind adapters so they can be implemented after camera and model choices are fixed.

