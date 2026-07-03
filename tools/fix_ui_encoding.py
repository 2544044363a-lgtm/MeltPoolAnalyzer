"""Fix garbled Chinese text in ui_pyqt5/mainwindow.ui.

The .ui file was corrupted: some UTF-8 byte sequences were damaged during
editing/transfer, causing replacement characters (U+FFFD) and garbled rendering.

This script identifies each <string> element by its surrounding XML context
and replaces corrupted content with correct Chinese text.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


# --- Mapping tables ---

# (widget_name, property) -> correct Chinese text
FIXES: dict[tuple[str, str], str] = {
    ("MainWindow", "windowTitle"): "熔池智能测量与分析系统",
    ("lblTitle", "text"): "熔池智能测量与分析系统",
    ("btnOpenCamera", "text"): "打开相机",
    ("btnStartDetect", "text"): "开始检测",
    ("btnStopDetect", "text"): "结束检测",
    ("btnCloseCamera", "text"): "关闭相机",
    ("grpMeltPoolMeasure", "title"): "熔池测量",
    ("lblWidthSet", "text"): "宽度设定值",
    ("lblWidthCurrent", "text"): "当前值",
    ("lblHeightSet", "text"): "高度设定值",
    ("lblHeightCurrent", "text"): "当前值",
    ("lblAreaSet", "text"): "面积设定值",
    ("lblAreaCurrent", "text"): "当前值",
    ("lblThresholdTitle", "text"): "基准阈值设定(%)",
    ("lblThresholdArrow", "text"): "→",
    ("lblCurrentPoolStatus", "text"): "当前熔池状态",
    ("lblLegendGood", "text"): "合格",
    ("lblLegendWarning", "text"): "警告",
    ("grpWeldDeviation", "title"): "焊缝偏差",
    ("lblWeldCenter", "text"): "焊缝中心位置:",
    ("lblPoolCenter", "text"): "熔池中心位置:",
    ("lblDeviation", "text"): "偏差值",
    ("btnCameraCalibration", "text"): "相机标定",
    ("lblWeldMode", "text"): "焊接方式",
    ("btnSaveResult", "text"): "保存结果",
    ("menuFile", "title"): "文件(&amp;F)",
    ("menuConfig", "title"): "配置(&amp;C)",
    ("actionOpenSource", "text"): "打开源",
    ("actionSaveResult", "text"): "保存结果",
    ("actionExit", "text"): "退出",
    ("actionCameraConfig", "text"): "相机配置",
    ("actionCalibrationConfig", "text"): "标定配置",
    ("actionRecipeConfig", "text"): "工艺配方",
}

# (widget_name, item_index) -> correct Chinese text
COMBO_FIXES: dict[tuple[str, int], str] = {
    ("comboWeldMode", 0): "激光焊",
    ("comboWeldMode", 1): "激光熔覆",
    ("comboWeldMode", 2): "电弧焊",
}


def _is_corrupted(s: str) -> bool:
    """Check if a string contains the Unicode replacement character (U+FFFD)."""
    return "�" in s


def _find_widget_name(lines: list[str], string_line_idx: int) -> str | None:
    """Search backwards from string_line_idx to find the enclosing widget/action name."""
    for j in range(string_line_idx, -1, -1):
        m = re.search(r'<(?:widget|action)\s+[^>]*name="([^"]+)"', lines[j])
        if m:
            return m.group(1)
    return None


def _find_property_name(lines: list[str], string_line_idx: int) -> str | None:
    """Search backwards from string_line_idx to find the enclosing property name."""
    for j in range(string_line_idx, -1, -1):
        m = re.search(r'<property\s+name="(text|title|windowTitle)">', lines[j])
        if m:
            return m.group(1)
    return None


def fix_ui_file(ui_path: Path) -> int:
    """Fix garbled Chinese text in a Qt .ui file.

    Returns the number of fixes applied.
    """
    raw = ui_path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    lines = text.split("\n")
    fixed_count = 0

    # --- Pass 1: Fix widget/action properties ---
    for i, line in enumerate(lines):
        string_m = re.match(r'^(.*)<string>(.*)</string>(.*)$', line)
        if not string_m:
            continue

        prefix, content, suffix = string_m.group(1), string_m.group(2), string_m.group(3)

        # Skip self-closing <string/> (not a content issue)
        if not content and "/" in line:
            continue

        widget_name = _find_widget_name(lines, i)
        prop_name = _find_property_name(lines, i)

        if widget_name is None or prop_name is None:
            continue

        key = (widget_name, prop_name)
        if key not in FIXES:
            continue

        correct = FIXES[key]
        if _is_corrupted(content) or set(content) != set(correct) and len(content) != len(correct):
            # Only fix if corrupted or obviously wrong (different char count due to corruption)
            pass
        else:
            # Already correct
            continue

        if content == correct:
            continue  # already fixed

        lines[i] = f"{prefix}<string>{correct}</string>{suffix}"
        fixed_count += 1
        print(f"  Fixed [{widget_name}].{prop_name}: {content!r} -> {correct}")

    # --- Pass 2: Fix ComboBox items ---
    current_widget: str | None = None
    item_index: int = -1

    for i, line in enumerate(lines):
        # Track current widget
        widget_m = re.search(r'<(?:widget|action)\s+[^>]*name="([^"]+)"', line)
        if widget_m:
            current_widget = widget_m.group(1)
            item_index = -1

        # Track item index within a widget (match <item> but not </item>)
        if re.match(r'^\s*<item>\s*$', line):
            item_index += 1

        # Fix string content
        string_m = re.match(r'^(.*)<string>(.*)</string>(.*)$', line)
        if not string_m:
            continue

        prefix, content, suffix = string_m.group(1), string_m.group(2), string_m.group(3)
        if not content:
            continue

        combo_key = (current_widget or "", item_index)
        if combo_key not in COMBO_FIXES:
            continue

        correct = COMBO_FIXES[combo_key]
        if content == correct:
            continue

        lines[i] = f"{prefix}<string>{correct}</string>{suffix}"
        fixed_count += 1
        print(f"  Fixed combo {current_widget}[{item_index}]: {content!r} -> {correct}")

    # --- Write back ---
    fixed_text = "\n".join(lines)

    # Verify: all content must be valid UTF-8
    try:
        fixed_bytes = fixed_text.encode("utf-8")
    except UnicodeEncodeError as e:
        print(f"ERROR: Fixed text still contains non-UTF-8 data: {e}")
        return -1

    # Backup original
    backup_path = ui_path.with_suffix(".ui.bak")
    if not backup_path.exists():
        raw_bytes = text.encode("utf-8", errors="replace")  # force valid UTF-8
        backup_path.write_bytes(raw_bytes)
        print(f"  Created backup: {backup_path}")

    ui_path.write_bytes(fixed_bytes)
    print(f"  Written: {ui_path}")
    return fixed_count


def main() -> int:
    ui_path = Path(__file__).resolve().parent.parent / "ui_pyqt5" / "mainwindow.ui"
    if not ui_path.exists():
        print(f"ERROR: {ui_path} not found")
        return 1

    print(f"Fixing: {ui_path}")
    count = fix_ui_file(ui_path)

    if count < 0:
        return 1
    print(f"\nFixed {count} strings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
