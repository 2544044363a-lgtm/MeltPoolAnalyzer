from __future__ import annotations

import importlib.util


def test_pyqt5_ui_snapshot_generation_is_optional(tmp_path):
    if importlib.util.find_spec("PyQt5") is None:
        return

    from tools.render_pyqt5_ui import render_snapshot

    output = render_snapshot(tmp_path / "snapshot.png", mock=True, width=900, height=640)

    assert output.exists()
    assert output.stat().st_size > 0
