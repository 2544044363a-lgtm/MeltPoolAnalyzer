# 工业熔池测量软件截图 UI 分析与 PyQt5 设计方案

## 1. UI 结构树

```text
MainWindow 熔池智能测量与分析系统
├── QMenuBar menuBar
│   ├── QMenu menuFile 文件(&F)
│   │   ├── QAction actionOpenSource 打开源
│   │   ├── QAction actionSaveResult 保存结果
│   │   └── QAction actionExit 退出
│   └── QMenu menuConfig 配置(&C)
│       ├── QAction actionCameraConfig 相机配置
│       ├── QAction actionCalibrationConfig 标定配置
│       └── QAction actionRecipeConfig 工艺配方
├── QWidget centralWidget
│   └── QVBoxLayout layoutRoot
│       ├── QLabel lblTitle 主标题
│       ├── QHBoxLayout layoutTopActions
│       │   ├── QPushButton btnOpenCamera 打开相机
│       │   ├── QPushButton btnStartDetect 开始检测
│       │   ├── QPushButton btnStopDetect 结束检测
│       │   └── QPushButton btnCloseCamera 关闭相机
│       ├── QHBoxLayout layoutMainArea
│       │   ├── QVBoxLayout layoutLeftPanel
│       │   │   ├── QGroupBox grpMeltPoolMeasure 熔池测量
│       │   │   │   └── QGridLayout layoutMeasureGrid
│       │   │   │       ├── 宽度设定值 / 当前值
│       │   │   │       ├── 高度设定值 / 当前值
│       │   │   │       ├── 面积设定值 / 当前值
│       │   │   │       └── 基准阈值设定
│       │   │   ├── QSpacerItem
│       │   │   └── QGroupBox grpPoolStatus 当前熔池状态
│       │   │       ├── QFrame frameCurrentStatusLamp 当前状态灯
│       │   │       └── 状态图例 很好 / 合格 / NG
│       │   └── QFrame frameVideoPanel
│       │       └── QLabel lblVideoCanvas 视频检测画布
│       ├── QGroupBox grpWeldDeviation 焊缝偏差
│       │   └── QGridLayout layoutDeviationGrid
│       │       ├── 焊缝中心位置
│       │       ├── 熔池中心位置
│       │       └── 偏差值
│       └── QHBoxLayout layoutBottomActions
│           ├── QPushButton btnCameraCalibration 相机标定
│           ├── QLabel lblWeldMode 焊接方式
│           ├── QComboBox comboWeldMode
│           └── QPushButton btnSaveResult 保存结果
└── QStatusBar statusBar
```

## 2. PyQt5 布局设计

整体采用 `QMainWindow + QWidget centralWidget + QVBoxLayout`。

### 2.1 顶部结构

- `QMenuBar` 放文件和配置入口。
- `lblTitle` 使用楷体/宋体风格，贴近截图。
- `layoutTopActions` 横向放置四个大按钮。
- 按钮顺序按现场操作流程排列：打开相机 -> 开始检测 -> 结束检测 -> 关闭相机。

### 2.2 主体结构

主体区域使用 `QHBoxLayout`：

- 左侧固定宽度约 500 px，用于参数和状态。
- 右侧视频区自适应拉伸，占主要空间。

左侧使用 `QVBoxLayout`：

- 上方 `grpMeltPoolMeasure` 放宽度、高度、面积、阈值。
- 中间加 `QSpacerItem`，模拟截图中的留白。
- 下方 `grpPoolStatus` 放当前状态和图例。

右侧使用 `QFrame + QLabel`：

- `frameVideoPanel` 是黑色工业监控画布。
- `lblVideoCanvas` 后续用于显示实时视频、检测 Mask、状态文字。

### 2.3 底部结构

- `grpWeldDeviation` 横向显示焊缝中心、熔池中心、偏差值。
- `layoutBottomActions` 放相机标定、焊接方式、保存结果。

## 3. objectName 命名规范

| 类型 | 前缀 | 示例 |
| --- | --- | --- |
| QMainWindow | MainWindow | `MainWindow` |
| QLabel | lbl | `lblTitle`, `lblVideoCanvas` |
| QPushButton | btn | `btnOpenCamera`, `btnSaveResult` |
| QLineEdit | edit | `editWidthSet`, `editDeviationValue` |
| QGroupBox | grp | `grpMeltPoolMeasure` |
| QFrame | frame | `frameVideoPanel`, `frameCurrentStatusLamp` |
| QComboBox | combo | `comboWeldMode` |
| QMenu | menu | `menuFile`, `menuConfig` |
| QAction | action | `actionOpenSource` |
| QLayout | layout | `layoutRoot`, `layoutMainArea` |

命名原则：

- 使用英文 objectName，避免中文控件名影响维护。
- 控件前缀体现类型。
- 名称体现业务含义，不使用 `pushButton_1` 这类自动名称。
- 当前值显示控件统一使用 `Current` 后缀。
- 设定值输入控件统一使用 `Set` 后缀。

## 4. mainwindow.ui 设计方案

文件位置：

```text
ui_pyqt5/mainwindow.ui
```

设计重点：

- 保持截图的“左参数、右视频、底偏差”结构。
- 灰色工业背景，黑色视频监控区。
- 输入框使用大号粗体数字，适合现场快速读取。
- 状态灯使用圆形色块：绿色、黄色、红色。
- 主按钮加大，适合触屏或工控机操作。
- 保留菜单栏和状态栏，符合传统 Windows 工业软件习惯。

## 5. mainwindow.py 代码说明

文件位置：

```text
ui_pyqt5/mainwindow.py
```

职责：

- 加载 `mainwindow.ui`。
- 设置窗口标题。
- 初始化状态栏文字。
- 不连接相机。
- 不运行检测。
- 不写数据库。
- 不实现任何业务逻辑。

运行方式：

```powershell
python ui_pyqt5\mainwindow.py
```

依赖：

```powershell
pip install PyQt5
```

