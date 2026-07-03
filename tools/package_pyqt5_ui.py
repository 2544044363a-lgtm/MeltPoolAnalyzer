"""Package the PyQt5 UI-only handoff files into a zip archive."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


@dataclass(frozen=True)
class PackageFile:
    path: str
    purpose: str


PACKAGE_FILES = [
    PackageFile("ui_pyqt5/mainwindow.ui", "Qt Designer UI layout"),
    PackageFile("ui_pyqt5/mainwindow.py", "PyQt5 UI-only loader with placeholder slots"),
    PackageFile("ui_pyqt5/display_state.py", "Display-state dataclass and mock sample states"),
    PackageFile("ui_pyqt5/theme.qss", "External industrial QSS theme"),
    PackageFile("ui_pyqt5/icons/chevron-down.svg", "Combo-box down-arrow icon"),
    PackageFile("ui_pyqt5/icons/open-camera.svg", "Open-camera button icon"),
    PackageFile("ui_pyqt5/icons/start-detect.svg", "Start-detection button icon"),
    PackageFile("ui_pyqt5/icons/stop-detect.svg", "Stop-detection button icon"),
    PackageFile("ui_pyqt5/icons/close-camera.svg", "Close-camera button icon"),
    PackageFile("ui_pyqt5/object_names.json", "Required objectName and prefix contract"),
    PackageFile("ui_pyqt5/README.md", "UI-only handoff README"),
    PackageFile("requirements_pyqt5_ui.txt", "Minimal PyQt5 preview dependency file"),
    PackageFile("tools/validate_qt_ui.py", "Standard-library UI objectName validator"),
    PackageFile("tools/render_pyqt5_ui.py", "Optional offscreen UI snapshot renderer"),
    PackageFile("docs/pyqt5_ui_design.md", "Screenshot analysis and PyQt5 layout design"),
    PackageFile("docs/pyqt5_ui_signal_contract.md", "Signal-slot integration contract"),
    PackageFile("docs/pyqt5_ui_display_state.md", "Display-state update API documentation"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Package PyQt5 UI-only handoff/archive artifacts")
    parser.add_argument(
        "--output",
        default="output/exports/pyqt5_ui_handoff.zip",
        help="Output zip path",
    )
    return parser.parse_args()


def package_pyqt5_ui(output: str | Path = "output/exports/pyqt5_ui_handoff.zip") -> Path:
    project_root = Path(__file__).resolve().parents[1]
    output_path = Path(output)
    if not output_path.is_absolute():
        output_path = project_root / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest(project_root)
    with ZipFile(output_path, "w", ZIP_DEFLATED) as zf:
        for item in PACKAGE_FILES:
            source = project_root / item.path
            zf.write(source, item.path)
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    manifest_path = output_path.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def build_manifest(project_root: Path) -> dict[str, object]:
    files: list[dict[str, object]] = []
    for item in PACKAGE_FILES:
        source = project_root / item.path
        if not source.exists():
            raise FileNotFoundError(source)
        data = source.read_bytes()
        files.append(
            {
                "path": item.path,
                "purpose": item.purpose,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )

    return {
        "package": "pyqt5_ui_handoff",
        "generated_at": datetime.now(UTC).isoformat(),
        "business_logic": False,
        "description": "Standalone PyQt5 UI-only handoff/archive package for industrial melt pool measurement interface.",
        "files": files,
    }


def main() -> int:
    args = parse_args()
    path = package_pyqt5_ui(args.output)
    print(f"PyQt5 UI handoff package: {path.resolve()}")
    print(f"Manifest: {path.with_suffix('.manifest.json').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
