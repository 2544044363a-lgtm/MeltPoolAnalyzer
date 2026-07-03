"""Render the PyQt5 UI-only template to a PNG snapshot.

This is a visual QA helper. It does not connect a camera, run detection,
write inspection data, or execute business logic.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render PyQt5 UI template to PNG")
    parser.add_argument(
        "--output",
        default="output/exports/pyqt5_ui_snapshot.png",
        help="Snapshot output PNG path",
    )
    parser.add_argument("--mock", action="store_true", help="Apply the WARNING mock state before rendering")
    parser.add_argument("--width", type=int, default=1458, help="Window width")
    parser.add_argument("--height", type=int, default=980, help="Window height")
    return parser.parse_args()


def render_snapshot(output: str | Path, mock: bool = False, width: int = 1458, height: int = 980) -> Path:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    project_root = Path(__file__).resolve().parents[1]
    ui_dir = project_root / "ui_pyqt5"
    if str(ui_dir) not in sys.path:
        sys.path.insert(0, str(ui_dir))

    from PyQt5.QtWidgets import QApplication
    from display_state import sample_states
    from mainwindow import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow(mock_preview=False)
    window.resize(width, height)
    if mock:
        window.apply_display_state(sample_states()[1])
    window.show()
    app.processEvents()

    pixmap = window.grab()
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not pixmap.save(str(output_path), "PNG"):
        raise RuntimeError(f"failed to save UI snapshot: {output_path}")

    window.close()
    app.processEvents()
    return output_path


def main() -> int:
    args = parse_args()
    try:
        path = render_snapshot(args.output, mock=args.mock, width=args.width, height=args.height)
    except ModuleNotFoundError as exc:
        if exc.name == "PyQt5":
            print("PyQt5 is not installed. Run: python -m pip install -r requirements_pyqt5_ui.txt")
            return 2
        raise
    print(f"PyQt5 UI snapshot: {path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
