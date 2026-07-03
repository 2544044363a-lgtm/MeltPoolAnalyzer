"""Validate a Qt Designer .ui file for handoff.

This script uses only Python's standard library. It does not require PyQt5.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


GENERIC_NAME_PATTERN = re.compile(
    r"^(pushButton|label|lineEdit|groupBox|frame|comboBox|widget|action|menu|horizontalLayout|verticalLayout|gridLayout)(_\d+)?$"
)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: python tools/validate_qt_ui.py <mainwindow.ui> <object_names.json>")
        return 2

    ui_path = Path(argv[1])
    spec_path = Path(argv[2])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    tree = ET.parse(ui_path)
    root = tree.getroot()

    objects = collect_objects(root)
    errors: list[str] = []

    for class_name, required_names in spec["required"].items():
        actual_names = objects.get(class_name, set())
        for name in required_names:
            if name not in actual_names:
                errors.append(f"Missing {class_name}: {name}")

    prefix_rules: dict[str, str] = spec.get("prefix_rules", {})
    allowed_exceptions = set(spec.get("allowed_exceptions", []))
    for class_name, names in objects.items():
        prefix = prefix_rules.get(class_name)
        for name in names:
            if GENERIC_NAME_PATTERN.match(name):
                errors.append(f"Generic objectName is not allowed: {class_name}.{name}")
            if prefix and name not in allowed_exceptions and not name.startswith(prefix):
                errors.append(f"Prefix mismatch: {class_name}.{name} should start with '{prefix}'")

    if errors:
        print("UI validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    total = sum(len(names) for names in objects.values())
    print(f"UI validation passed: {total} named widgets/actions checked.")
    return 0


def collect_objects(root: ET.Element) -> dict[str, set[str]]:
    objects: dict[str, set[str]] = {}
    for element in root.iter():
        class_name = element.attrib.get("class")
        object_name = element.attrib.get("name")
        if element.tag == "action" and object_name:
            objects.setdefault("QAction", set()).add(object_name)
            continue
        if class_name and object_name and element.tag in {"widget", "layout"}:
            objects.setdefault(class_name, set()).add(object_name)
    return objects


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
