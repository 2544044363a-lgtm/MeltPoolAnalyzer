# PyQt5 UI Display State API

## 1. 目的

`ui_pyqt5/display_state.py` 定义了 UI 显示层的数据模型。

它只描述界面要显示什么，不包含任何业务逻辑：

- 不连接相机。
- 不运行检测。
- 不写数据库。
- 不导出结果。

## 2. UiDisplayState

```python
UiDisplayState(
    status="GOOD",
    width_current="1.44",
    height_current="2.26",
    area_current="2.39",
    weld_center="433",
    pool_center="431",
    deviation="2.00",
    video_text="Status: GOOD\nMax Deviation: 19.8%",
    status_message="熔池状态 GOOD",
)
```

字段说明：

| 字段 | 对应控件 | 含义 |
| --- | --- | --- |
| `status` | `frameCurrentStatusLamp` | GOOD/WARNING/NG/IDLE |
| `width_current` | `editWidthCurrent` | 熔池宽度当前值 |
| `height_current` | `editHeightCurrent` | 熔池高度当前值 |
| `area_current` | `editAreaCurrent` | 熔池面积当前值 |
| `weld_center` | `editWeldCenterValue` | 焊缝中心位置 |
| `pool_center` | `editPoolCenterValue` | 熔池中心位置 |
| `deviation` | `editDeviationValue` | 偏差值 |
| `video_text` | `lblVideoCanvas` | 视频区占位显示 |
| `status_message` | `statusBar` | 底部状态栏提示 |

## 3. 更新接口

`MainWindow.apply_display_state(state)` 是后续业务层更新 UI 的唯一推荐入口。

示例：

```python
state = UiDisplayState(status="WARNING", width_current="1.62")
window.apply_display_state(state)
```

## 4. 模拟预览

运行：

```powershell
python ui_pyqt5\mainwindow.py --mock
```

效果：

- 状态灯在 GOOD/WARNING/NG 之间切换。
- 宽度、高度、面积、中心位置、偏差值同步变化。
- 视频区显示模拟状态文字。

该模式仅用于 UI 动态检查，不代表真实检测结果。
