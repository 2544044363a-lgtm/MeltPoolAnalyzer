"""UI-only display state models.

These dataclasses describe what the PyQt5 UI should display. They do not
contain camera, detection, database, or model logic.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UiDisplayState:
    """Current values shown on the industrial UI."""

    status: str = "IDLE"
    width_current: str = "--"
    height_current: str = "--"
    area_current: str = "--"
    weld_center: str = "--"
    pool_center: str = "--"
    deviation: str = "--"
    video_text: str = "Status: IDLE"
    status_message: str = "UI 模板已加载，未连接业务逻辑"


def sample_states() -> list[UiDisplayState]:
    """Return deterministic sample states for UI visual preview."""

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
