"""Parameter settings page with camera/model/recipe/system sub-tabs."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.utils.config import load_json, save_json


class SettingsPage(QWidget):
    """Configuration management page with 4 parameter groups."""

    config_changed = pyqtSignal(str, str, object)  # config_file, field_path, new_value

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config_dir = Path("config")
        self._setup_ui()
        self._load_all()

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        self._camera_group = _CameraSettingsGroup()
        tabs.addTab(self._camera_group, "相机参数")

        self._model_group = _ModelSettingsGroup()
        tabs.addTab(self._model_group, "模型参数")

        self._recipe_group = _RecipeSettingsGroup()
        tabs.addTab(self._recipe_group, "判定阈值")

        self._system_group = _SystemSettingsGroup()
        tabs.addTab(self._system_group, "系统设置")

        # Action buttons
        btn_row = QHBoxLayout()
        btn_save = QPushButton("保存全部配置")
        btn_save.clicked.connect(self._save_all)
        btn_reset = QPushButton("恢复默认")
        btn_reset.clicked.connect(self._load_all)
        btn_row.addStretch()
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_reset)

        layout.addWidget(tabs)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    def _load_all(self) -> None:
        self._camera_group.load(self._config_dir / "camera_config.json")
        self._model_group.load(self._config_dir / "model_config.json")
        self._recipe_group.load(self._config_dir / "recipe.json")
        self._system_group.load(self._config_dir / "system_config.json")

    def _save_all(self) -> None:
        self._camera_group.save(self._config_dir / "camera_config.json")
        self._model_group.save(self._config_dir / "model_config.json")
        self._recipe_group.save(self._config_dir / "recipe.json")
        self._system_group.save(self._config_dir / "system_config.json")
        self.config_changed.emit("all", "", {})
        QMessageBox.information(self, "配置已保存", "所有配置已写入 config/ 目录。")


# ======================================================================
class _CameraSettingsGroup(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build()
        self.load(Path("config/camera_config.json"))

    def _build(self) -> None:
        layout = QFormLayout(self)
        self._driver = QComboBox()
        self._driver.addItems(["opencv", "hikvision_mvs", "basler_pylon", "video_file"])
        self._device_id = QSpinBox(); self._device_id.setRange(0, 99)
        self._width = QSpinBox(); self._width.setRange(0, 9999); self._width.setValue(2448)
        self._height = QSpinBox(); self._height.setRange(0, 9999); self._height.setValue(2048)
        self._fps = QSpinBox(); self._fps.setRange(1, 200); self._fps.setValue(30)
        self._exposure = QSpinBox(); self._exposure.setRange(1, 999999); self._exposure.setSuffix(" us")
        self._gain = QDoubleSpinBox(); self._gain.setRange(0, 48); self._gain.setDecimals(1)
        self._auto_exposure = QCheckBox("自动曝光（现场须关闭）")
        layout.addRow("驱动:", self._driver)
        layout.addRow("设备 ID:", self._device_id)
        layout.addRow("分辨率宽:", self._width)
        layout.addRow("分辨率高:", self._height)
        layout.addRow("帧率:", self._fps)
        layout.addRow("曝光:", self._exposure)
        layout.addRow("增益:", self._gain)
        layout.addRow("", self._auto_exposure)

    def load(self, path: Path) -> None:
        data = load_json(path)
        cam = data.get("camera", data)
        self._driver.setCurrentText(cam.get("driver", "opencv"))
        self._device_id.setValue(cam.get("device_id", 0))
        res = cam.get("resolution", [2448, 2048])
        self._width.setValue(res[0] if res else 2448)
        self._height.setValue(res[1] if len(res) > 1 else 2048)
        self._fps.setValue(cam.get("fps", 30))
        self._exposure.setValue(cam.get("exposure_us", 500))
        self._gain.setValue(cam.get("gain", 0.0))
        self._auto_exposure.setChecked(cam.get("auto_exposure", False))

    def save(self, path: Path) -> None:
        data = load_json(path)
        data.setdefault("camera", {})
        data["camera"].update({
            "driver": self._driver.currentText(),
            "device_id": self._device_id.value(),
            "resolution": [self._width.value(), self._height.value()],
            "fps": self._fps.value(),
            "exposure_us": self._exposure.value(),
            "gain": self._gain.value(),
            "auto_exposure": self._auto_exposure.isChecked(),
        })
        save_json(path, data)


# ======================================================================
class _ModelSettingsGroup(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build()
        self.load(Path("config/model_config.json"))

    def _build(self) -> None:
        layout = QFormLayout(self)
        self._model_path = QLineEdit()
        self._conf = QDoubleSpinBox(); self._conf.setRange(0.0, 1.0); self._conf.setSingleStep(0.05); self._conf.setValue(0.5)
        self._iou = QDoubleSpinBox(); self._iou.setRange(0.0, 1.0); self._iou.setSingleStep(0.05); self._iou.setValue(0.45)
        self._input_w = QSpinBox(); self._input_w.setRange(128, 1920); self._input_w.setValue(640)
        self._input_h = QSpinBox(); self._input_h.setRange(128, 1920); self._input_h.setValue(640)
        self._backend = QComboBox(); self._backend.addItems(["pytorch", "onnx", "tensorrt", "threshold"])
        self._min_area = QSpinBox(); self._min_area.setRange(1, 10000); self._min_area.setValue(20)
        layout.addRow("模型路径:", self._model_path)
        layout.addRow("置信度阈值:", self._conf)
        layout.addRow("IoU 阈值:", self._iou)
        layout.addRow("输入宽:", self._input_w)
        layout.addRow("输入高:", self._input_h)
        layout.addRow("推理后端:", self._backend)
        layout.addRow("最小 Mask 面积:", self._min_area)

    def load(self, path: Path) -> None:
        data = load_json(path)
        self._model_path.setText(data.get("model_path", ""))
        self._conf.setValue(data.get("confidence_threshold", 0.5))
        self._iou.setValue(data.get("iou_threshold", 0.45))
        inp = data.get("input_size", [640, 640])
        self._input_w.setValue(inp[0] if inp else 640)
        self._input_h.setValue(inp[1] if len(inp) > 1 else 640)
        self._backend.setCurrentText(data.get("backend", "pytorch"))
        self._min_area.setValue(data.get("min_mask_area", 20))

    def save(self, path: Path) -> None:
        data = load_json(path)
        data.update({
            "model_path": self._model_path.text(),
            "confidence_threshold": self._conf.value(),
            "iou_threshold": self._iou.value(),
            "input_size": [self._input_w.value(), self._input_h.value()],
            "backend": self._backend.currentText(),
            "min_mask_area": self._min_area.value(),
        })
        save_json(path, data)


# ======================================================================
class _RecipeSettingsGroup(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build()
        self.load(Path("config/recipe.json"))

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        def _bound_group(title: str, fields: list[tuple[str, QWidget]]) -> QGroupBox:
            grp = QGroupBox(title)
            form = QFormLayout(grp)
            for label, widget in fields:
                form.addRow(label, widget)
            return grp

        self._w_min = QDoubleSpinBox(); self._w_min.setRange(0, 9999); self._w_min.setValue(10)
        self._w_max = QDoubleSpinBox(); self._w_max.setRange(0, 9999); self._w_max.setValue(500)
        self._h_min = QDoubleSpinBox(); self._h_min.setRange(0, 9999); self._h_min.setValue(5)
        self._h_max = QDoubleSpinBox(); self._h_max.setRange(0, 9999); self._h_max.setValue(300)
        self._a_min = QDoubleSpinBox(); self._a_min.setRange(0, 999999); self._a_min.setValue(50)
        self._a_max = QDoubleSpinBox(); self._a_max.setRange(0, 999999); self._a_max.setValue(50000)
        self._d_max = QDoubleSpinBox(); self._d_max.setRange(0, 9999); self._d_max.setValue(50)
        self._conf_min = QDoubleSpinBox(); self._conf_min.setRange(0, 1); self._conf_min.setSingleStep(0.05); self._conf_min.setValue(0.5)
        self._cons_ng = QSpinBox(); self._cons_ng.setRange(1, 1000); self._cons_ng.setValue(5)
        self._cons_warn = QSpinBox(); self._cons_warn.setRange(1, 1000); self._cons_warn.setValue(10)
        self._center_jump = QDoubleSpinBox(); self._center_jump.setRange(0, 9999); self._center_jump.setValue(30)
        self._window = QSpinBox(); self._window.setRange(1, 1000); self._window.setValue(30)

        layout.addWidget(_bound_group("尺寸阈值 (px)", [
            ("宽度最小:", self._w_min), ("宽度最大:", self._w_max),
            ("高度最小:", self._h_min), ("高度最大:", self._h_max),
            ("面积最小:", self._a_min), ("面积最大:", self._a_max),
        ]))
        layout.addWidget(_bound_group("判定参数", [
            ("偏差上限(px):", self._d_max),
            ("最低置信度:", self._conf_min),
        ]))
        layout.addWidget(_bound_group("异常检测", [
            ("连续 NG 帧:", self._cons_ng),
            ("连续 WARNING 帧:", self._cons_warn),
            ("中心跳变阈值(px):", self._center_jump),
            ("滑动窗口:", self._window),
        ]))

    def load(self, path: Path) -> None:
        data = load_json(path)
        j = data.get("judgment", data)
        self._w_min.setValue(j.get("width_px", {}).get("minimum", 10))
        self._w_max.setValue(j.get("width_px", {}).get("maximum", 500))
        self._h_min.setValue(j.get("height_px", {}).get("minimum", 5))
        self._h_max.setValue(j.get("height_px", {}).get("maximum", 300))
        self._a_min.setValue(j.get("area_px", {}).get("minimum", 50))
        self._a_max.setValue(j.get("area_px", {}).get("maximum", 50000))
        self._d_max.setValue(j.get("deviation_px", {}).get("maximum", 50))
        self._conf_min.setValue(j.get("confidence", {}).get("minimum", 0.5))
        a = data.get("anomaly", data)
        self._cons_ng.setValue(a.get("consecutive_ng_frames", 5))
        self._cons_warn.setValue(a.get("consecutive_warning_frames", 10))
        self._center_jump.setValue(a.get("center_jump_threshold_px", 30))
        self._window.setValue(a.get("window_size", 30))

    def save(self, path: Path) -> None:
        data = load_json(path)
        data["judgment"] = {
            "width_px": {"minimum": self._w_min.value(), "maximum": self._w_max.value()},
            "height_px": {"minimum": self._h_min.value(), "maximum": self._h_max.value()},
            "area_px": {"minimum": self._a_min.value(), "maximum": self._a_max.value()},
            "deviation_px": {"maximum": self._d_max.value()},
            "confidence": {"minimum": self._conf_min.value()},
        }
        data["anomaly"] = {
            "consecutive_ng_frames": self._cons_ng.value(),
            "consecutive_warning_frames": self._cons_warn.value(),
            "center_jump_threshold_px": self._center_jump.value(),
            "window_size": self._window.value(),
        }
        save_json(path, data)


# ======================================================================
class _SystemSettingsGroup(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build()
        self.load(Path("config/system_config.json"))

    def _build(self) -> None:
        layout = QFormLayout(self)
        self._log_level = QComboBox(); self._log_level.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self._log_keep = QSpinBox(); self._log_keep.setRange(1, 365); self._log_keep.setValue(30)
        self._db_path = QLineEdit()
        self._disk_warn = QDoubleSpinBox(); self._disk_warn.setRange(0.1, 100); self._disk_warn.setValue(5); self._disk_warn.setSuffix(" GB")
        self._disk_crit = QDoubleSpinBox(); self._disk_crit.setRange(0.1, 100); self._disk_crit.setValue(1); self._disk_crit.setSuffix(" GB")
        self._target_fps = QSpinBox(); self._target_fps.setRange(1, 120); self._target_fps.setValue(20)
        layout.addRow("日志级别:", self._log_level)
        layout.addRow("日志保留(天):", self._log_keep)
        layout.addRow("数据库路径:", self._db_path)
        layout.addRow("磁盘告警阈值:", self._disk_warn)
        layout.addRow("磁盘严重阈值:", self._disk_crit)
        layout.addRow("目标 FPS:", self._target_fps)

    def load(self, path: Path) -> None:
        data = load_json(path)
        log = data.get("logging", data)
        self._log_level.setCurrentText(log.get("level", "INFO"))
        self._log_keep.setValue(log.get("backup_count", 30))
        db = data.get("database", data)
        self._db_path.setText(db.get("path", "output/database/meltpool.db"))
        st = data.get("storage", data)
        self._disk_warn.setValue(st.get("disk_warning_threshold_gb", 5))
        self._disk_crit.setValue(st.get("disk_critical_threshold_gb", 1))
        perf = data.get("performance", data)
        self._target_fps.setValue(perf.get("target_fps", 20))

    def save(self, path: Path) -> None:
        data = load_json(path)
        data.setdefault("logging", {})
        data["logging"].update({"level": self._log_level.currentText(), "backup_count": self._log_keep.value()})
        data.setdefault("database", {})
        data["database"]["path"] = self._db_path.text()
        data.setdefault("storage", {})
        data["storage"].update({
            "disk_warning_threshold_gb": self._disk_warn.value(),
            "disk_critical_threshold_gb": self._disk_crit.value(),
        })
        data.setdefault("performance", {})
        data["performance"]["target_fps"] = self._target_fps.value()
        save_json(path, data)
