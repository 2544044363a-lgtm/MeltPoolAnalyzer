# CLAUDE.md

> 工业熔池智能测量与分析系统 — 工业交付版

## 项目简介

面向焊接、激光熔覆、增材制造的 Windows 工控机工业视觉检测软件。以工业相机 SDK 实时采图为输入，完成熔池分割、几何测量、焊缝偏差分析、过程稳定性监控、质量判定（GOOD/WARNING/NG）、数据追溯、日志审计与异常报警。

**交付目标：** 工控机连续稳定运行 ≥8h，工业相机 SDK 适配、标定与畸变矫正、多线程实时架构、ONNX/TensorRT 推理、SQLite 数据追溯、一键诊断包、EXE 打包，支持现场部署与验收。

## 技术栈（已锁定）

| 层 | 选型 | 说明 |
|---|---|---|
| 语言 | Python 3.11 | 固定大版本 |
| UI | PyQt6 | Windows 原生渲染 |
| 图像处理 | OpenCV 4.x, NumPy, SciPy | 版本锁定在 requirements.txt |
| AI 推理 | Ultralytics YOLO11m-seg | 交付时转 ONNX Runtime / TensorRT |
| 数据存储 | SQLite（主存储），CSV / Excel（导出） | WAL 模式，批量写入 |
| 日志 | Python logging + TimedRotatingFileHandler | 按天滚动，关键事件 JSON 结构化 |
| 性能监控 | psutil（CPU/内存/磁盘），pynvml（GPU/显存） | 无 NVIDIA 显卡时降级 |
| 打包 | Nuitka | 附带模型、配置模板、标定文件 |

## 常用命令

```bash
# 虚拟环境
python -m venv venv
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 运行（在线模式）
python main.py

# 离线调试（无相机，用录制视频回放）
python main.py --source video/test.mp4

# 单元测试 + 覆盖率
pytest tests/ -v --cov=src --cov-report=html --cov-report=term

# 代码质量
ruff check src/
mypy src/

# Nuitka 打包（工业交付）
python -m nuitka --standalone --windows-console-mode=disable --enable-plugin=pyqt6 main.py

# 依赖版本锁定
pip freeze > requirements_lock.txt
```

## 软件架构

### 分层架构

```
┌──────────────────────────────────────────────────┐
│  UI 交互层 (PyQt6)                                │
│  实时检测 │ 参数设置 │ 标定 │ 历史查询 │ 诊断      │
├──────────────────────────────────────────────────┤
│  判定报警层                                        │
│  规则引擎: GOOD / WARNING / NG + 异常码             │
├──────────────────────────────────────────────────┤
│  稳定性与异常层                                     │
│  滑动窗口统计 │ 面积/尺寸/中心突变检测 │ 连续异常帧计数 │
├──────────────────────────────────────────────────┤
│  测量分析层                                        │
│  旋转矩形几何 │ 焊缝偏差(垂直距离) │ 卡尔曼/滑动平均 │
├──────────────────────────────────────────────────┤
│  AI 推理层 (ONNX Runtime / TensorRT 部署)          │
│  YOLO-Seg → Mask + BBox + Confidence + 推理耗时    │
├──────────────────────────────────────────────────┤
│  图像处理层                                        │
│  ROI 裁剪 │ 畸变矫正 │ 去噪 │ 过曝检测 │ Gamma      │
├──────────────────────────────────────────────────┤
│  设备接入层 (适配器模式)                             │
│  BaseCamera → 海康MVS │ Basler pylon │ OpenCV(备用) │
└──────────────────────────────────────────────────┘
```

### 线程模型

```
采集线程 ──FixedSizeQueue──▶ 推理线程 ──FixedSizeQueue──▶ 测量线程
    │         (max 16)              (max 4)                   │
    │                                                         │
    ├── 丢帧计数 ──────────────────────────────▶ 存储线程      │
    │                                          (异步批量写入)   │
    │                                               │          │
    └── 相机状态信号 ─────────────────────────────────┤          │
                                                    │          │
                                              UI 主线程          │
                                        (仅刷新显示与处理交互)     │
```

- 队列有界，队列满时丢弃最旧帧，保证端到端延迟可控
- 存储线程以 N 条/批或 M 秒间隔 flush SQLite，不阻塞测量链路
- 各阶段耗时通过 `perf_counter_ns()` 记录，上报性能监控
- UI 主线程通过 `pyqtSignal` 接收数据，不跨线程操作 QWidget

## 目录结构

```
MeltPoolAnalyzer/
├── main.py                      # 入口
├── build.spec                   # Nuitka 打包配置
├── requirements.txt
├── requirements_lock.txt        # 冻结版本
├── CLAUDE.md
├── docs/                        # 设计文档、验收说明
│   ├── architecture.md
│   ├── deployment.md
│   └── acceptance_test.md
├── config/                      # 配置文件
│   ├── camera_config.json       # 曝光、增益、帧率、触发模式
│   ├── calibration.json         # 内参、畸变系数、像素比例、基准线
│   ├── recipe.json              # 工艺配方与判定阈值
│   ├── model_config.json        # 模型路径、输入尺寸、置信度阈值
│   └── system_config.json       # 保存路径、日志等级、磁盘阈值
├── src/
│   ├── ui/                      # PyQt6 界面
│   │   ├── main_window.py       # 主窗口与页面路由
│   │   ├── live_view.py         # 实时检测页：视频 + 叠加层
│   │   ├── settings_page.py     # 参数设置页：相机/模型/ROI/判定
│   │   ├── calibration_page.py  # 标定页：内参/比例/基准线
│   │   ├── history_page.py      # 历史查询页：查询/趋势图/导出
│   │   └── diagnostics_page.py  # 诊断页：日志/性能/诊断包导出
│   ├── camera/                  # 设备接入层
│   │   ├── base_camera.py       # BaseCamera 抽象基类
│   │   ├── hikvision_camera.py  # 海康 MVS SDK 适配
│   │   ├── basler_camera.py     # Basler pylon SDK 适配
│   │   ├── opencv_camera.py     # OpenCV 备用
│   │   └── video_source.py      # 离线视频/网络流回放
│   ├── preprocessing/           # 图像处理层
│   │   ├── roi.py               # ROI 裁剪
│   │   ├── denoise.py           # 高斯/中值滤波
│   │   ├── calibration.py       # 畸变矫正 + 像素→毫米
│   │   └── overexposure.py      # 过曝检测
│   ├── inference/               # AI 推理层
│   │   ├── model_loader.py      # 模型加载（PyTorch/ONNX/TensorRT）
│   │   ├── segmentor.py         # 分割推理 + Mask 输出
│   │   └── postprocess.py      # Mask 后处理：过滤/填充/平滑
│   ├── measurement/             # 测量分析层
│   │   ├── geometry.py          # 宽度/高度/面积/周长/圆度/长宽比
│   │   ├── deviation.py         # 焊缝中心线 + 偏差(px & mm)
│   │   └── filter.py            # 滑动平均/中值滤波/卡尔曼滤波
│   ├── analysis/                # 稳定性与异常层
│   │   ├── stability.py         # 滑动窗口统计与波动分析
│   │   └── anomaly.py           # 突变检测 + 连续异常判定
│   ├── judgment/                # 判定报警层
│   │   ├── rule_engine.py       # 多条件规则引擎
│   │   └── thresholds.py        # 阈值管理 + 配方导入导出
│   ├── data/                    # 数据管理层
│   │   ├── database.py          # SQLite CRUD + 批量写入
│   │   ├── schema.sql           # 建表语句
│   │   ├── logger_setup.py      # 日志系统初始化
│   │   └── export.py            # CSV/Excel 导出
│   └── utils/                   # 公共工具
│       ├── config.py            # 配置加载/热更新
│       ├── monitor.py           # 性能监控（psutil + pynvml）
│       └── diagnostics.py       # 一键诊断包
├── models/                      # AI 模型文件
│   ├── yolov8nD.pt              # PyTorch 模型（nano-Dynamic 自定义）
│   ├── yolov8nD.onnx            # ONNX 导出
│   ├── yolov8nD.engine          # TensorRT 引擎（可选）
│   └── README.md                # 模型版本/训练参数/评估结果
├── data/                        # 数据集
│   ├── images/
│   ├── labels/
│   ├── train.txt / val.txt / test.txt
│   └── README.md
├── calibrations/                # 标定文件存档
│   ├── default_calibration.json
│   └── history/                 # 历史标定版本
├── tests/
│   ├── conftest.py              # fixture: MockCamera, 测试标定参数
│   ├── test_camera.py
│   ├── test_preprocessing.py
│   ├── test_inference.py
│   ├── test_measurement.py
│   ├── test_stability.py
│   ├── test_judgment.py
│   ├── test_database.py
│   └── test_integration.py      # 全链路集成测试（离线视频回放）
└── output/                      # 运行时输出（gitignore）
    ├── database/
    ├── logs/
    ├── screenshots/
    └── exports/
```

## 编码约定

### 命名规范

| 元素 | 规范 | 示例 |
|------|------|------|
| 模块/文件 | `snake_case` | `rule_engine.py`, `base_camera.py` |
| 类 | `PascalCase` | `RuleEngine`, `BaseCamera`, `MainWindow` |
| 函数/方法 | `snake_case` | `calculate_width()`, `load_calibration()` |
| 常量 | `UPPER_SNAKE_CASE` | `MAX_QUEUE_SIZE`, `DEFAULT_EXPOSURE_US` |
| 私有成员 | `_leading_underscore` | `_frame_queue`, `_async_write_batch()` |
| QWidget 子类 | `PascalCase` + 控件类型后缀 | `LiveViewWidget`, `ExposureSpinBox` |

### 类型注解

所有公开函数必须有完整类型注解和 docstring：

```python
from dataclasses import dataclass
import numpy as np

@dataclass
class PoolGeometry:
    width_px: float
    height_px: float
    area_px: float
    width_mm: float
    height_mm: float
    area_mm2: float
    center_x: float
    center_y: float
    circularity: float
    aspect_ratio: float

def measure_pool(mask: np.ndarray, calibration: Calibration) -> PoolGeometry:
    """测量熔池几何参数。

    Args:
        mask: 二值化 Mask，shape (H, W)，dtype uint8，255 为前景
        calibration: 已加载的标定参数

    Returns:
        PoolGeometry: 包含像素值和毫米值两组数据

    Raises:
        ValueError: mask 为空或全背景
    """
    ...
```

### 异常处理

工业软件不允许静默吞异常，分层处理：

```python
# 设备层：可恢复异常，有限重试
async def grab_frame(self, retries: int = 3) -> np.ndarray:
    for attempt in range(retries):
        try:
            return self._camera.grab()
        except CameraTimeoutError:
            self._logger.warning(f"Frame timeout, retry {attempt + 1}/{retries}")
    raise CameraConnectionError("Camera unresponsive after retries")

# 推理层：致命异常，通知 UI 切换状态
try:
    mask, confidence = self._model.predict(frame)
except ModelInferenceError:
    self._logger.error("Model inference failed", exc_info=True)
    self.system_state_changed.emit(SystemState.FAULT)
    return InferenceResult.empty()

# 存储层：降级保障
try:
    self._db.insert_batch(records)
except DatabaseWriteError:
    self._logger.error("DB write failed, falling back to CSV")
    self._csv_writer.append(records)
```

### 日志规范

```python
import logging
logger = logging.getLogger(__name__)

# 级别使用：
# DEBUG   — 逐帧数值、像素级中间结果（仅开发调试开启）
# INFO    — 相机连接/断开、模型加载、检测开始/结束、标定加载
# WARNING — 单次丢帧、置信度偏低、磁盘空间预警、配置降级默认
# ERROR   — 连续丢帧 ≥N 帧、模型推理失败、保存失败、线程异常退出
```

结构化关键事件：

```python
logger.info(json.dumps({
    "event": "camera_connected",
    "driver": "hikvision_mvs",
    "model": "MV-CA050-20GM",
    "serial": "SN20240618001",
    "width": 2448,
    "height": 2048,
    "fps": 30,
    "timestamp": time.time(),
}))
```

### UI 与业务分离

- UI 层：只持有 QWidget/QObject、信号槽连接、显示刷新、用户输入校验
- 业务层：测量、判定、存储、分析 不得直接 import 或操作 QWidget
- 跨线程通信：业务线程持有 `pyqtSignal`，数据通过信号发射到 UI 线程 queued connection
- 严禁跨线程直接调用 QWidget 方法

### 配置管理

- 所有可调参数（阈值、路径、模型参数）必须在配置 JSON 中有对应项，代码中零硬编码
- 配置加载失败时使用出厂默认值，记录 WARNING 日志，UI 右下角给出"配置异常"标识
- 运行时修改配置后通过 `ConfigUpdated` 信号通知相关模块热加载
- 关键配置变更（标定、配方、判定阈值）写入审计日志，记入数据库 `config_changes` 表

## 数据与存储

### 数据库表结构

```sql
-- 检测记录主表
CREATE TABLE inspection_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,                  -- ISO 8601 UTC
    frame_number INTEGER,
    camera_id TEXT,
    recipe_id TEXT,
    -- 像素值
    width_px REAL, height_px REAL, area_px REAL,
    perimeter_px REAL, circularity REAL, aspect_ratio REAL,
    -- 毫米值
    width_mm REAL, height_mm REAL, area_mm2 REAL,
    deviation_px REAL, deviation_mm REAL,
    deviation_direction TEXT,                 -- LEFT / RIGHT
    -- 判定
    confidence REAL,
    status TEXT NOT NULL,                     -- GOOD / WARNING / NG
    anomaly_codes TEXT,                       -- JSON array, e.g. ["WIDTH_OVER","CENTER_JUMP"]
    -- 追溯
    calibration_version TEXT,
    model_version TEXT,
    screenshot_path TEXT,
    video_clip_path TEXT
);
CREATE INDEX idx_records_timestamp ON inspection_records(timestamp);
CREATE INDEX idx_records_status ON inspection_records(status);
CREATE INDEX idx_records_recipe ON inspection_records(recipe_id);

-- 配置变更审计表
CREATE TABLE config_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    config_file TEXT NOT NULL,
    field_path TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    operator TEXT DEFAULT 'SYSTEM'
);

-- 系统事件表（启动/关闭/异常/告警）
CREATE TABLE system_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    event_type TEXT NOT NULL,                -- STARTUP / SHUTDOWN / CAMERA_CONNECT / CAMERA_DISCONNECT / ERROR / ALARM
    event_data TEXT,                          -- JSON
    severity TEXT DEFAULT 'INFO'
);
CREATE INDEX idx_events_timestamp ON system_events(timestamp);
CREATE INDEX idx_events_type ON system_events(event_type);
```

### 数据库写入约束

- 不在推理/测量线程中直接写库，通过 `Queue` 投递到存储线程
- 批量写入：每 50 条或每 2 秒 flush 一次
- SQLite 使用 WAL 模式，避免读写锁冲突
- 写入失败时降级为 CSV 追加写入，保证数据不丢
- 数据库文件上限可配置，超出时自动 rotate 或提示

## 关键约束（AI 编码时必须遵守）

1. **工业相机不可假定 OpenCV 兼容** — 必须走适配器模式，所有相机实现继承 `BaseCamera` 抽象基类
2. **测量值必须基于标定后的图像** — 无标定时只出像素值，不出毫米值，UI 标注"未标定"
3. **固定曝光和光学链路** — 自动曝光必须关闭，否则测量值不可比
4. **不混淆缺陷检测与状态监控** — 当前系统判断熔池形态偏差和过程异常；气孔/裂纹/未熔合等需要额外传感器或后处理模块
5. **有限队列 + 跳帧** — 不允许无限缓存帧，队列满时丢弃最旧帧
6. **磁盘空间保护** — 每次批量写入前检查剩余空间，低于阈值时停止截图和视频存储，仅保留结构化数值数据，UI 给出告警
7. **异常不能导致程序崩溃** — 所有线程的 `run()` 必须包裹顶层级 `try/except`，异常通过信号通知 UI 并写入日志
8. **标定/配方/模型版本必须可追溯** — 每条检测记录中携带版本信息，版本变更写入审计日志

## 验收标准

### 功能验收
- 工业相机稳定连接、断开、掉线自动重连（≤3 次，间隔递增）
- 实时画面 + Mask 叠加 + 焊缝线 + 偏差线，无明显卡顿
- 宽度/高度/面积/偏差实时刷新，像素值和毫米值同时显示
- GOOD/WARNING/NG 判定正确执行，异常码可查
- 检测数据、截图、日志可查询、可导出
- 标定、阈值、配方可配置、可导入导出、修改有审计记录

### 精度验收
- 熔池分割 mAP50: 测试集 ≥ 0.95
- 宽度/高度测量误差: 标准样件 ≤ 5%
- 中心位置误差: ≤ 3 像素
- 偏差测量误差: ≤ 0.10 mm（取决于相机分辨率和视场）

### 性能验收
- 连续运行 ≥ 8h 无崩溃、无内存持续增长
- GPU 模式下实时显示 ≥ 20 FPS
- 单帧端到端延迟记录：采集/推理/测量/显示 四个阶段耗时
- 丢帧率可记录
- 磁盘空间不足时告警，不崩溃

## 测试策略

- **单元测试** (pytest)：测量算法、规则引擎每个判定条件、滤波算法、标定计算
- **集成测试** (pytest + MockCamera)：采集→预处理→推理→后处理→测量→判定 全链路离线回放
- **MockCamera**：回放预先录制的帧序列，可注入丢帧/过曝/空帧等异常场景
- **验收测试**：标准样件测量误差、8h 稳定性、内存 profile、磁盘保护逻辑
- **性能回归**：每次模型或推理后端变更后对比推理耗时和端到端延迟

## 当前状态

项目处于规划阶段。技术计划书已完成，尚未开始编码。

## 参考

- [熔池智能测量与分析系统项目技术计划书.md](熔池智能测量与分析系统项目技术计划书.md)
- 模型版本记录: `models/README.md`
- 标定参数模板: `calibrations/`
- 数据集说明: `data/README.md`
