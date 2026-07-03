"""PyQt5 UI-only main window.

This file intentionally implements UI loading only. It does not connect a
camera, run detection, write data, or implement any business logic.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt5 import uic
from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox

from display_state import UiDisplayState, sample_states


_ICON_DIR = Path(__file__).with_name("icons")
_ACTION_ICON_FILES = {
    "link": "open-camera.svg",
    "play": "start-detect.svg",
    "pause": "stop-detect.svg",
    "stop": "close-camera.svg",
}


def _make_button_icon(kind: str) -> QIcon:
    """Create small monochrome action icons for top-row buttons."""
    icon_path = _ICON_DIR / _ACTION_ICON_FILES.get(kind, "")
    if icon_path.exists():
        return QIcon(str(icon_path))

    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    color = QColor("#6a7076")
    pen = QPen(color, 2.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    if kind == "link":
        painter.save()
        painter.translate(8.5, 15.0)
        painter.rotate(-40)
        painter.drawRoundedRect(QRectF(-4.7, -3.0, 9.4, 6.0), 3.0, 3.0)
        painter.restore()
        painter.save()
        painter.translate(15.5, 9.0)
        painter.rotate(-40)
        painter.drawRoundedRect(QRectF(-4.7, -3.0, 9.4, 6.0), 3.0, 3.0)
        painter.restore()
        painter.drawLine(QPointF(10.4, 13.4), QPointF(13.6, 10.6))
    elif kind == "play":
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawPolygon(QPolygonF([QPointF(10.0, 7.5), QPointF(10.0, 16.5), QPointF(16.5, 12.0)]))
    elif kind == "pause":
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawRoundedRect(QRectF(8.8, 7.8, 2.5, 8.4), 0.8, 0.8)
        painter.drawRoundedRect(QRectF(12.7, 7.8, 2.5, 8.4), 0.8, 0.8)
    elif kind == "stop":
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawEllipse(QPointF(12.0, 12.0), 9.0, 9.0)
        painter.setBrush(QBrush(QColor("#ffffff")))
        painter.drawRoundedRect(QRectF(8.5, 8.5, 7.0, 7.0), 1.0, 1.0)

    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    """UI-only industrial melt pool measurement window."""

    def __init__(self, mock_preview: bool = False) -> None:
        super().__init__()
        ui_path = Path(__file__).with_name("mainwindow.ui")
        uic.loadUi(str(ui_path), self)
        self._load_theme()
        self.setWindowTitle("熔池智能测量与分析系统")
        self.statusBar.showMessage("UI 模板已加载，未连接业务逻辑")
        self._setup_action_button_icons()
        self._connect_ui_signals()
        self.apply_display_state(UiDisplayState())
        self._mock_states = sample_states()
        self._mock_index = 0
        self._mock_timer = QTimer(self)
        self._mock_timer.setInterval(1200)
        self._mock_timer.timeout.connect(self._advance_mock_state)
        if mock_preview:
            self._mock_timer.start()
            self.statusBar.showMessage("模拟预览模式：仅用于 UI 动态检查")

    def _load_theme(self) -> None:
        """Load the UI-only QSS theme next to the Designer file."""

        theme_path = Path(__file__).with_name("theme.qss")
        if theme_path.exists():
            chevron_path = (Path(__file__).with_name("icons") / "chevron-down.svg").resolve()
            stylesheet = theme_path.read_text(encoding="utf-8")
            stylesheet = stylesheet.replace(
                "__CHEVRON_DOWN_SVG__",
                chevron_path.as_posix(),
            )
            self.setStyleSheet(stylesheet)

    def _setup_action_button_icons(self) -> None:
        """Apply compact left-side icons to the top action buttons."""

        icon_size = QSize(22, 22)
        button_icons = {
            self.btnOpenCamera: "link",
            self.btnStartDetect: "play",
            self.btnStopDetect: "pause",
            self.btnCloseCamera: "stop",
        }
        for button, icon_kind in button_icons.items():
            button.setIcon(_make_button_icon(icon_kind))
            button.setIconSize(icon_size)

    def _connect_ui_signals(self) -> None:
        """Connect UI controls to placeholder slots.

        These slots are intentionally UI-only and do not execute business
        behavior. They mark the future integration points for camera,
        detection, calibration, configuration, and saving.
        """

        self.btnOpenCamera.clicked.connect(self.on_open_camera_clicked)
        self.btnStartDetect.clicked.connect(self.on_start_detect_clicked)
        self.btnStopDetect.clicked.connect(self.on_stop_detect_clicked)
        self.btnCloseCamera.clicked.connect(self.on_close_camera_clicked)
        self.btnCameraCalibration.clicked.connect(self.on_camera_calibration_clicked)
        self.btnSaveResult.clicked.connect(self.on_save_result_clicked)

        self.actionOpenSource.triggered.connect(self.on_open_source_triggered)
        self.actionSaveResult.triggered.connect(self.on_save_result_clicked)
        self.actionExit.triggered.connect(self.close)
        self.actionCameraConfig.triggered.connect(self.on_camera_config_triggered)
        self.actionCalibrationConfig.triggered.connect(self.on_calibration_config_triggered)
        self.actionRecipeConfig.triggered.connect(self.on_recipe_config_triggered)

    def on_open_camera_clicked(self) -> None:
        self.statusBar.showMessage("打开相机：UI 占位，待接入相机模块")

    def on_start_detect_clicked(self) -> None:
        self.statusBar.showMessage("开始检测：UI 占位，待接入检测流程")
        self.apply_display_state(
            UiDisplayState(
                status="WARNING",
                video_text="Status: READY\nWaiting for camera / video source",
                status_message="开始检测：UI 占位，待接入检测流程",
            )
        )

    def on_stop_detect_clicked(self) -> None:
        self.statusBar.showMessage("结束检测：UI 占位")
        self.apply_display_state(UiDisplayState())

    def on_close_camera_clicked(self) -> None:
        self.statusBar.showMessage("关闭相机：UI 占位")
        self.apply_display_state(UiDisplayState(status="IDLE", video_text="Status: CLOSED", status_message="关闭相机：UI 占位"))

    def on_camera_calibration_clicked(self) -> None:
        self._show_placeholder("相机标定")

    def on_save_result_clicked(self) -> None:
        self._show_placeholder("保存结果")

    def on_open_source_triggered(self) -> None:
        self._show_placeholder("打开源")

    def on_camera_config_triggered(self) -> None:
        self._show_placeholder("相机配置")

    def on_calibration_config_triggered(self) -> None:
        self._show_placeholder("标定配置")

    def on_recipe_config_triggered(self) -> None:
        self._show_placeholder("工艺配方")

    def set_pool_status(self, status: str) -> None:
        """Set the UI status lamp color only."""

        colors = {
            "GOOD": "#008a00",
            "WARNING": "#ffe600",
            "NG": "#ff2500",
            "IDLE": "#8c959c",
        }
        color = colors.get(status, colors["IDLE"])
        self.frameCurrentStatusLamp.setStyleSheet(
            f"background-color: {color}; border-radius: 24px; border: 1px solid #5d676d;"
        )

    def apply_display_state(self, state: UiDisplayState) -> None:
        """Apply display-only values to UI widgets.

        This is the future business integration boundary: controller code can
        compute values elsewhere and pass a state object here. The method only
        updates widgets.
        """

        self.editWidthCurrent.setText(state.width_current)
        self.editHeightCurrent.setText(state.height_current)
        self.editAreaCurrent.setText(state.area_current)
        self.lblVideoCanvas.setText(state.video_text)
        self.set_pool_status(state.status)
        self.statusBar.showMessage(state.status_message)

    def reset_sample_values(self) -> None:
        """Reset display fields to the UI template sample values."""

        self.apply_display_state(sample_states()[0])

    def _advance_mock_state(self) -> None:
        self._mock_index = (self._mock_index + 1) % len(self._mock_states)
        self.apply_display_state(self._mock_states[self._mock_index])

    def _show_placeholder(self, title: str) -> None:
        QMessageBox.information(self, title, f"{title} 是 UI 占位入口，尚未接入业务逻辑。")
        self.statusBar.showMessage(f"{title}：UI 占位，待接入业务逻辑")


# Preferred CJK font families for Chinese Windows environments.
_CJK_FONT_FAMILIES = [
    "Microsoft YaHei",
    "Microsoft JhengHei",
    "SimHei",
    "SimSun",
    "NSimSun",
    "FangSong",
    "KaiTi",
]


def _setup_chinese_font(app: QApplication) -> None:
    """Configure a default application font that can render CJK glyphs."""
    available = {f.lower() for f in QFontDatabase.families()}
    family = next((f for f in _CJK_FONT_FAMILIES if f.lower() in available), None)

    if family is not None:
        font = QFont(family, 9)
        font.setStyleHint(QFont.StyleHint.System)
        app.setFont(font)
    else:
        font = QFont()
        # setFamilies requires Qt >=5.13 / PyQt5 >=5.13
        if hasattr(font, "setFamilies"):
            font.setFamilies(_CJK_FONT_FAMILIES)
        font.setPixelSize(13)
        app.setFont(font)


def main() -> int:
    app = QApplication(sys.argv)
    _setup_chinese_font(app)
    window = MainWindow(mock_preview="--mock" in sys.argv)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
