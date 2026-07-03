from __future__ import annotations

import json
from zipfile import ZipFile

from tools.package_pyqt5_ui import PACKAGE_FILES, package_pyqt5_ui


def test_pyqt5_ui_handoff_package_contains_expected_files(tmp_path):
    output = package_pyqt5_ui(tmp_path / "handoff.zip")

    assert output.exists()
    assert output.stat().st_size > 0

    with ZipFile(output) as zf:
        names = set(zf.namelist())
        for item in PACKAGE_FILES:
            assert item.path in names
        assert "manifest.json" in names
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))

    assert manifest["package"] == "pyqt5_ui_handoff"
    assert manifest["business_logic"] is False
    assert len(manifest["files"]) == len(PACKAGE_FILES)
