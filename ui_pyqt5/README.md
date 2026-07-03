# PyQt5 UI-Only Template

This folder contains a standalone PyQt5 interface template based on the industrial melt pool measurement screenshot.

It intentionally contains **no business logic**:

- no camera connection
- no AI detection
- no database writes
- no result export
- no industrial SDK calls

## Files

| File | Purpose |
| --- | --- |
| `mainwindow.ui` | Qt Designer editable UI file |
| `mainwindow.py` | Minimal PyQt5 loader |
| `theme.qss` | External industrial QSS theme |
| `object_names.json` | Required objectName inventory |

## Preview

Install only the PyQt5 UI dependency:

```powershell
python -m pip install -r requirements_pyqt5_ui.txt
```

Run:

```powershell
python ui_pyqt5\mainwindow.py
```

Mock dynamic preview:

```powershell
python ui_pyqt5\mainwindow.py --mock
```

## Validate Without PyQt5

```powershell
python tools\validate_qt_ui.py ui_pyqt5\mainwindow.ui ui_pyqt5\object_names.json
```

This checks:

- XML validity
- required widget/action objectNames
- basic prefix naming rules
- absence of Qt Designer auto-generated names such as `pushButton`, `label_2`, `lineEdit_3`

## Placeholder Signal Slots

`mainwindow.py` connects all major buttons and menu actions to placeholder slots. These slots only update the status bar or show a placeholder dialog.

The signal-slot contract is documented in:

```text
docs/pyqt5_ui_signal_contract.md
```

This keeps the handoff clear: UI controls are ready for integration, but no business logic is implemented here.

## Display State API

The display-only update API is documented in:

```text
docs/pyqt5_ui_display_state.md
```

Future business code should update the UI through `MainWindow.apply_display_state(state)`.

## Designer Notes

- Keep `objectName` values stable after handoff.
- Business code should access controls by these objectNames.
- Layout adjustments can be made in Qt Designer as long as names remain unchanged.
- Visual adjustments should be made in `theme.qss` so style changes do not disturb the Designer layout.
- If a control is renamed intentionally, update `object_names.json` and the integration code together.
