"""UI display state model — the single-source-of-truth for updating the UI.

Defines ``UiDisplayState``: a frozen dataclass describing what the industrial
PyQt6 window should display. It contains no business logic, no camera access,
no database writes, and no model inference.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UiDisplayState:
    """Current values shown on the melt-pool industrial UI.

    Every field maps to a specific widget ``objectName`` in
    ``ui_pyqt5/mainwindow.ui`` (see ``docs/pyqt5_ui_signal_contract.md``).
    """

    status: str = "IDLE"           # GOOD | WARNING | NG | IDLE → frameCurrentStatusLamp
    width_current: str = "--"      # editWidthCurrent
    height_current: str = "--"     # editHeightCurrent
    area_current: str = "--"       # editAreaCurrent
    weld_center: str = "--"        # editWeldCenterValue
    pool_center: str = "--"        # editPoolCenterValue
    deviation: str = "--"          # editDeviationValue
    video_text: str = "Status: IDLE"     # lblVideoCanvas (text fallback)
    status_message: str = "就绪"          # statusBar


def sample_states() -> list[UiDisplayState]:
    """Return deterministic sample states for mock preview mode.

    These simulate GOOD / WARNING / NG scenarios so the UI can be validated
    without a camera, model, or detection pipeline.
    """
    return [
        UiDisplayState(
            status="GOOD",
            width_current="1.44",
            height_current="2.26",
            area_current="2.39",
            weld_center="433",
            pool_center="431",
            deviation="2.00",
            video_text="Status: GOOD\nSigned Deviation: -2.00px/-0.020mm\nW:95 H:149 A:10453",
            status_message="模拟预览：熔池状态 GOOD",
        ),
        UiDisplayState(
            status="WARNING",
            width_current="1.61",
            height_current="2.19",
            area_current="2.55",
            weld_center="433",
            pool_center="438",
            deviation="5.00",
            video_text="Status: WARNING\nSigned Deviation: 5.00px/0.050mm\nW:101 H:144 A:11240",
            status_message="模拟预览：熔池波动 WARNING",
        ),
        UiDisplayState(
            status="NG",
            width_current="1.82",
            height_current="1.96",
            area_current="3.04",
            weld_center="433",
            pool_center="449",
            deviation="16.00",
            video_text="Status: NG\nSigned Deviation: 16.00px/0.160mm\nW:122 H:131 A:13780",
            status_message="模拟预览：偏差超限 NG",
        ),
    ]
