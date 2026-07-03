from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
UI_PATH = PROJECT_ROOT / "ui_pyqt5" / "mainwindow.ui"
THEME_PATH = PROJECT_ROOT / "ui_pyqt5" / "theme.qss"
LOADER_PATH = PROJECT_ROOT / "ui_pyqt5" / "mainwindow.py"


def test_pyqt5_theme_file_contains_required_industrial_selectors():
    theme = THEME_PATH.read_text(encoding="utf-8")

    required_selectors = [
        "QMainWindow",
        "QMenuBar",
        "QStatusBar",
        "QGroupBox",
        "QPushButton",
        "QLineEdit",
        "QComboBox",
        "QFrame#frameVideoPanel",
        "QLabel#lblVideoCanvas",
        "QFrame#frameCurrentStatusLamp",
        "QFrame#frameLegendGood",
        "QFrame#frameLegendWarning",
        "QFrame#frameLegendNg",
    ]

    for selector in required_selectors:
        assert selector in theme


def test_pyqt5_designer_file_does_not_embed_large_global_stylesheet():
    root = ET.parse(UI_PATH).getroot()
    stylesheet_properties = [
        prop
        for prop in root.iter("property")
        if prop.attrib.get("name") == "styleSheet"
    ]

    assert stylesheet_properties == []


def test_pyqt5_loader_applies_external_theme():
    source = LOADER_PATH.read_text(encoding="utf-8")

    assert "theme.qss" in source
    assert "self.setStyleSheet" in source
    assert "_load_theme" in source


def test_pyqt5_top_action_buttons_define_icons():
    root = ET.parse(UI_PATH).getroot()
    expected_icons = {
        "btnOpenCamera": "icons/open-camera.svg",
        "btnStartDetect": "icons/start-detect.svg",
        "btnStopDetect": "icons/stop-detect.svg",
        "btnCloseCamera": "icons/close-camera.svg",
    }

    for button_name, icon_path in expected_icons.items():
        button = root.find(f".//widget[@name='{button_name}']")
        assert button is not None

        normaloff = button.find("./property[@name='icon']/iconset/normaloff")
        assert normaloff is not None
        assert normaloff.text == icon_path

        assert (PROJECT_ROOT / "ui_pyqt5" / icon_path).exists()


def test_pyqt5_package_includes_icon_assets():
    from tools.package_pyqt5_ui import PACKAGE_FILES

    packaged_paths = {item.path for item in PACKAGE_FILES}

    assert "ui_pyqt5/icons/chevron-down.svg" in packaged_paths
    assert "ui_pyqt5/icons/open-camera.svg" in packaged_paths
    assert "ui_pyqt5/icons/start-detect.svg" in packaged_paths
    assert "ui_pyqt5/icons/stop-detect.svg" in packaged_paths
    assert "ui_pyqt5/icons/close-camera.svg" in packaged_paths
