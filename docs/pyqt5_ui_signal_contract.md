# PyQt5 UI 信号槽接入契约

## 1. 目标

本文件定义 `ui_pyqt5/mainwindow.ui` 与后续业务代码之间的接入边界。

当前阶段只实现 UI 占位交互，不实现任何业务逻辑：

- 不连接工业相机。
- 不启动检测线程。
- 不运行 AI 模型。
- 不写入数据库。
- 不导出真实检测数据。

## 2. 主按钮接入点

| 控件 | 槽函数 | 后续业务含义 | 当前行为 |
| --- | --- | --- | --- |
| `btnOpenCamera` | `on_open_camera_clicked()` | 打开相机或选择视频源 | 状态栏提示 |
| `btnStartDetect` | `on_start_detect_clicked()` | 启动检测线程 | 状态栏提示，状态灯变黄 |
| `btnStopDetect` | `on_stop_detect_clicked()` | 停止检测线程 | 状态栏提示，状态灯变绿 |
| `btnCloseCamera` | `on_close_camera_clicked()` | 释放相机资源 | 状态栏提示，视频区显示 CLOSED |
| `btnCameraCalibration` | `on_camera_calibration_clicked()` | 打开标定窗口 | 弹出占位提示 |
| `btnSaveResult` | `on_save_result_clicked()` | 保存或导出结果 | 弹出占位提示 |

## 3. 菜单动作接入点

| QAction | 槽函数 | 后续业务含义 |
| --- | --- | --- |
| `actionOpenSource` | `on_open_source_triggered()` | 打开图片、视频或相机源 |
| `actionSaveResult` | `on_save_result_clicked()` | 导出 CSV/Excel 或保存截图 |
| `actionExit` | `close()` | 关闭窗口 |
| `actionCameraConfig` | `on_camera_config_triggered()` | 打开相机配置 |
| `actionCalibrationConfig` | `on_calibration_config_triggered()` | 打开标定配置 |
| `actionRecipeConfig` | `on_recipe_config_triggered()` | 打开工艺配方配置 |

## 4. 状态灯约定

状态灯控件：

```text
frameCurrentStatusLamp
```

状态颜色：

| 状态 | 颜色 | 含义 |
| --- | --- | --- |
| GOOD | 绿色 `#008a00` | 熔池状态正常 |
| WARNING | 黄色 `#ffe600` | 检测中、待确认或轻微异常 |
| NG | 红色 `#ff2500` | 检测不合格 |
| IDLE | 灰色 `#8c959c` | 未连接或关闭 |

## 5. 数据显示控件约定

| 控件 | 显示内容 |
| --- | --- |
| `editWidthCurrent` | 熔池宽度当前值 |
| `editHeightCurrent` | 熔池高度当前值 |
| `editAreaCurrent` | 熔池面积当前值 |
| `editWeldCenterValue` | 焊缝中心位置 |
| `editPoolCenterValue` | 熔池中心位置 |
| `editDeviationValue` | 偏差值 |
| `lblVideoCanvas` | 视频、图片、Mask 叠加或状态文本 |

## 6. 接入原则

- UI 层只负责显示和用户交互。
- 检测、相机、数据库、模型推理应放在业务层模块中。
- 业务层通过信号或明确的控制器接口更新 UI。
- 不在 UI 文件中写业务参数。
- 不随意修改 `objectName`，如需修改必须同步更新 `ui_pyqt5/object_names.json`。

## 7. 推荐 UI 更新入口

后续业务层不要逐个操作控件，推荐统一调用：

```python
MainWindow.apply_display_state(state)
```

其中 `state` 来自：

```python
from ui_pyqt5.display_state import UiDisplayState
```

这样 UI 控件更新集中在窗口类内部，业务层不需要知道每个控件的具体名称。
