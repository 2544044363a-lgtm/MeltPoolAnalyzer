"""Calibration management page."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.utils.config import load_json, save_json


class CalibrationPage(QWidget):
    """Load, view, validate and export calibration files."""

    calibration_loaded = pyqtSignal(dict)  # calibration data dict

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._current_data: dict = {}
        self._setup_ui()

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)

        # --- left panel ---
        left = QVBoxLayout()

        info = QGroupBox("标定信息")
        form = QFormLayout(info)
        self._lbl_version = QLabel("--")
        self._lbl_operator = QLabel("--")
        self._lbl_lens = QLabel("--")
        self._lbl_wd = QLabel("--")
        self._lbl_pixel_mm = QLabel("--")
        self._lbl_weld_line = QLabel("--")
        self._lbl_roi = QLabel("--")
        form.addRow("版本:", self._lbl_version)
        form.addRow("操作者:", self._lbl_operator)
        form.addRow("镜头焦距(mm):", self._lbl_lens)
        form.addRow("工作距离(mm):", self._lbl_wd)
        form.addRow("像素比例(mm):", self._lbl_pixel_mm)
        form.addRow("焊缝基准线:", self._lbl_weld_line)
        form.addRow("ROI:", self._lbl_roi)

        btn_layout = QHBoxLayout()
        self._btn_load = QPushButton("加载标定文件")
        self._btn_load.clicked.connect(self._load_calibration)
        self._btn_validate = QPushButton("验证标定")
        self._btn_validate.clicked.connect(self._validate)
        btn_layout.addWidget(self._btn_load)
        btn_layout.addWidget(self._btn_validate)

        left.addWidget(info)
        left.addLayout(btn_layout)
        left.addStretch()

        # --- right panel ---
        right = QVBoxLayout()
        self._canvas = _WeldLineCanvas()
        right.addWidget(QLabel("焊缝基准线预览"))
        right.addWidget(self._canvas, 1)

        layout.addLayout(left, 1)
        layout.addLayout(right, 2)

    # ------------------------------------------------------------------
    def _load_calibration(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "打开标定文件", "config", "JSON (*.json)"
        )
        if not path:
            return
        self._current_data = load_json(path)
        self._update_display()
        self.calibration_loaded.emit(self._current_data)

    def _validate(self) -> None:
        if not self._current_data:
            QMessageBox.information(self, "提示", "请先加载标定文件。")
            return
        issues: list[str] = []
        if not self._current_data.get("pixel_size_mm"):
            issues.append("缺少 pixel_size_mm")
        if "camera_matrix" not in self._current_data:
            issues.append("缺少 camera_matrix")
        if issues:
            QMessageBox.warning(self, "标定验证", "发现以下问题:\n" + "\n".join(f"  - {i}" for i in issues))
        else:
            QMessageBox.information(self, "标定验证", "标定文件格式正确。")

    def _update_display(self) -> None:
        d = self._current_data
        self._lbl_version.setText(str(d.get("calibration_version", "--")))
        self._lbl_operator.setText(str(d.get("operator", "--")))
        self._lbl_lens.setText(str(d.get("lens_focal_length_mm", "--")))
        self._lbl_wd.setText(str(d.get("working_distance_mm", "--")))
        self._lbl_pixel_mm.setText(str(d.get("pixel_size_mm", "--")))
        wl = d.get("weld_line", {})
        if wl:
            self._lbl_weld_line.setText(
                f"({wl.get('x1',0):.0f},{wl.get('y1',0):.0f}) → ({wl.get('x2',0):.0f},{wl.get('y2',0):.0f})"
            )
        roi = d.get("roi", {})
        if roi:
            self._lbl_roi.setText(
                f"x={roi.get('x',0)} y={roi.get('y',0)} w={roi.get('width',0)} h={roi.get('height',0)}"
            )
        self._canvas.set_weld_line(wl)


class _WeldLineCanvas(QWidget):
    """Simple QPainter canvas showing the weld line on a dark background."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._x1 = 100.0
        self._y1 = 200.0
        self._x2 = 700.0
        self._y2 = 200.0
        self.setMinimumSize(400, 300)
        self.setStyleSheet("background: #1a1a1a; border: 1px solid #444;")

    def set_weld_line(self, wl: dict) -> None:
        if wl:
            self._x1 = float(wl.get("x1", self._x1))
            self._y1 = float(wl.get("y1", self._y1))
            self._x2 = float(wl.get("x2", self._x2))
            self._y2 = float(wl.get("y2", self._y2))
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        scale_x = w / 800.0
        scale_y = h / 400.0

        x1, y1 = self._x1 * scale_x, self._y1 * scale_y
        x2, y2 = self._x2 * scale_x, self._y2 * scale_y

        # Weld line (green)
        pen = QPen(Qt.GlobalColor.green, 2)
        painter.setPen(pen)
        painter.drawLine(int(x1), int(y1), int(x2), int(y2))

        # Pool center dot (red)
        pen = QPen(Qt.GlobalColor.red, 6)
        painter.setPen(pen)
        cx = (x1 + x2) / 2
        cy = y1 + 40 * scale_y  # simulated deviation
        painter.drawPoint(int(cx), int(cy))

        # Deviation line (yellow dashed)
        pen = QPen(Qt.GlobalColor.yellow, 1, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(int(cx), int(y1), int(cx), int(cy))

        painter.end()
