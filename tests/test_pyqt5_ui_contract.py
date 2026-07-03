from __future__ import annotations

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.validate_qt_ui import collect_objects, main as validate_ui_main


ROOT = Path(__file__).resolve().parents[1]


def test_pyqt5_ui_object_names_contract_passes():
    result = validate_ui_main(
        [
            "validate_qt_ui.py",
            str(ROOT / "ui_pyqt5" / "mainwindow.ui"),
            str(ROOT / "ui_pyqt5" / "object_names.json"),
        ]
    )

    assert result == 0


def test_pyqt5_ui_contains_required_top_level_regions():
    root = ET.parse(ROOT / "ui_pyqt5" / "mainwindow.ui").getroot()
    objects = collect_objects(root)

    assert "grpMeltPoolMeasure" in objects["QGroupBox"]
    assert "grpPoolStatus" in objects["QGroupBox"]
    assert "frameVideoPanel" in objects["QFrame"]


def test_pyqt5_display_state_samples_are_deterministic():
    import sys

    ui_dir = str(ROOT / "ui_pyqt5")
    if ui_dir not in sys.path:
        sys.path.insert(0, ui_dir)
    from display_state import UiDisplayState, sample_states

    states = sample_states()

    assert [state.status for state in states] == ["GOOD", "WARNING", "NG"]
    assert states[0].width_current == "1.44"
    assert UiDisplayState().status == "IDLE"


def test_pyqt5_mainwindow_import_is_optional():
    if importlib.util.find_spec("PyQt5") is None:
        return

    import os
    import sys

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    ui_dir = str(ROOT / "ui_pyqt5")
    if ui_dir not in sys.path:
        sys.path.insert(0, ui_dir)
    from PyQt5.QtWidgets import QApplication
    from mainwindow import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow(mock_preview=False)
    assert window.windowTitle() == "熔池智能测量与分析系统"
    window.close()
    app.processEvents()
