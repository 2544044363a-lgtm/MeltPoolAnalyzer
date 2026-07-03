# 电流状态熔池对比分析工具实现计划

## 目标

在现有项目基础上新增一个离线分析工具，用于比较三类焊接电流状态下的熔池变化：

- `normal`：正常电流状态
- `current_up`：电流增加状态
- `current_down`：电流减少状态

该功能只作为项目内工具实现，不接入 UI。第一阶段先构建最小可行版本，能够批量处理三类视频、导出逐帧特征表和基础统计表；后续再增强图表、报告、采样、稳定区间截取和判别规则。

## 设计原则

- 复用现有离线检测管线，不重写熔池分割和测量逻辑。
- 实验分析逻辑独立于 `src/pipeline/offline.py`，避免把“电流状态研究”耦合进基础检测管线。
- 第一版优先保证数据可用、结果可复查，不追求复杂模型。
- 所有输出落到 `output/experiments/<experiment_id>/`，便于归档和复现。
- 不修改 UI，不新增 UI 页面，不影响实时检测主流程。

## 推荐目录结构

输入数据建议按状态目录组织：

```text
data/experiments/current_study/
  normal/
    normal_01.mp4
    normal_02.mp4
  current_up/
    up_01.mp4
    up_02.mp4
  current_down/
    down_01.mp4
    down_02.mp4
```

新增配置文件：

```text
config/current_experiment.json
```

示例结构：

```json
{
  "experiment_id": "current_study_001",
  "states": {
    "normal": {
      "label": "正常电流",
      "current_a": 120,
      "source_dir": "data/experiments/current_study/normal"
    },
    "current_up": {
      "label": "电流增加",
      "current_a": 140,
      "source_dir": "data/experiments/current_study/current_up"
    },
    "current_down": {
      "label": "电流减少",
      "current_a": 100,
      "source_dir": "data/experiments/current_study/current_down"
    }
  },
  "analysis": {
    "sample_fps": null,
    "stable_start_s": 0.0,
    "stable_end_s": null,
    "window_size_frames": 30
  }
}
```

## 输出目录结构

```text
output/experiments/current_study_001/
  frame_features.csv
  video_summary.csv
  state_summary.csv
  report.md
  figures/
    area_time_compare.png
    width_time_compare.png
    area_boxplot.png
    area_width_scatter.png
```

## 模块划分

### 新增分析模块

```text
src/analysis/current_experiment.py
```

职责：

- 读取实验配置。
- 收集三类状态下的视频文件。
- 调用现有 `OfflineDetectionPipeline` 做逐帧处理。
- 将每帧 `FrameProcessResult` 转换为结构化特征行。
- 生成 `frame_features.csv`、`video_summary.csv`、`state_summary.csv`。
- 后续增强阶段生成图表和 Markdown 报告。

### 新增工具入口

```text
tools/analyze_current_experiment.py
```

用法：

```bash
python tools/analyze_current_experiment.py config/current_experiment.json
```

可选参数后续扩展：

```bash
python tools/analyze_current_experiment.py config/current_experiment.json --limit 300
python tools/analyze_current_experiment.py config/current_experiment.json --no-figures
python tools/analyze_current_experiment.py config/current_experiment.json --output output/experiments/custom_run
```

## 逐帧特征表字段

`frame_features.csv` 每一行代表一个视频中的一帧主熔池结果。

第一版字段：

```text
experiment_id
state
state_label
current_a
video_id
source_path
frame_number
time_s
status
confidence
area_px
width_px
height_px
aspect_ratio
center_x
center_y
deviation_px
deviation_mm
deviation_direction
anomaly_codes
overexposed_ratio
stability_status
```

后续增强字段：

```text
pool_count
pool_id
area_mm2
width_mm
height_mm
left_right_area_diff_px2
left_right_area_diff_mm2
area_sliding_variance
area_fluctuation_percent
mean_brightness
max_brightness
brightness_std
no_detection_flag
```

## 汇总表字段

### `video_summary.csv`

每个视频一行：

```text
experiment_id
state
state_label
current_a
video_id
source_path
processed_frames
good_frames
warning_frames
ng_frames
error_frames
area_mean
area_std
area_cv
width_mean
width_std
height_mean
height_std
aspect_ratio_mean
deviation_abs_mean
deviation_abs_std
overexposed_mean
```

### `state_summary.csv`

每个状态一行：

```text
experiment_id
state
state_label
current_a
video_count
frame_count
good_ratio
warning_ratio
ng_ratio
area_mean
area_std
area_cv
width_mean
width_std
height_mean
height_std
aspect_ratio_mean
deviation_abs_mean
deviation_abs_std
overexposed_mean
```

## 实现阶段

## 阶段 1：最小可行版本 MVP

目标：不做图表、不做报告，先把三类视频批量转成可分析 CSV。

### 1.1 新增实验配置文件模板

新增：

```text
config/current_experiment.example.json
```

内容包含：

- `experiment_id`
- 三个状态的 `label`、`current_a`、`source_dir`
- 基础分析参数

验收标准：

- 配置文件可以被标准 JSON 解析。
- 三个状态字段完整。

### 1.2 新增实验配置加载与校验

在 `src/analysis/current_experiment.py` 中实现：

- `load_experiment_config(path)`
- `validate_experiment_config(config)`
- `iter_state_sources(config)`

校验规则：

- 必须包含 `normal`、`current_up`、`current_down` 三个状态。
- 每个状态必须包含 `source_dir`。
- `source_dir` 不存在时给出清晰错误。
- 支持 `.mp4`、`.avi`、`.mkv`、`.mov`、图片目录或图片文件，第一版优先视频文件。

验收标准：

- 配置缺字段时能报明确错误。
- 能列出三类状态下的所有视频路径。

### 1.3 复用现有离线管线逐帧处理视频

实现：

- 对每个视频创建 `OfflineDetectionPipeline`。
- 使用现有视频读取方式逐帧处理。
- 每帧得到 `FrameProcessResult`。
- 不要求写入正式业务数据库；可以使用临时 SQLite 数据库或 `persist_records=False` 模式。

建议：

- 第一版默认 `persist_records=False`，避免实验分析污染业务数据库。
- 如果现有 pipeline 强依赖 `Database`，则使用实验目录下的临时数据库：

```text
output/experiments/<experiment_id>/experiment.db
```

验收标准：

- 三类视频都能被逐帧处理。
- 每个视频处理失败时不影响其他视频，错误进入日志或 summary。

### 1.4 导出 `frame_features.csv`

把每帧结果转换成 CSV 行。

必须包含：

- 状态标签
- 视频路径
- 帧号
- 时间
- 面积
- 宽度
- 高度
- 长宽比
- 中心点
- 偏移
- 置信度
- 状态
- 异常码
- 过曝比例

验收标准：

- 运行工具后生成 `frame_features.csv`。
- CSV 能用 Excel 打开。
- 每一行能追溯到状态、视频和帧号。

### 1.5 导出 `video_summary.csv` 和 `state_summary.csv`

基于 `frame_features.csv` 统计：

- 均值
- 标准差
- 变异系数 CV
- GOOD / WARNING / NG 比例
- 偏移绝对值均值

验收标准：

- 每个视频有一行 `video_summary`。
- 每个状态有一行 `state_summary`。
- `normal`、`current_up`、`current_down` 三行必须齐全。

### 1.6 新增工具脚本

新增：

```text
tools/analyze_current_experiment.py
```

命令：

```bash
python tools/analyze_current_experiment.py config/current_experiment.example.json
```

验收标准：

- 命令能运行。
- 输出目录自动创建。
- 终端打印处理进度和输出路径。

### 1.7 MVP 测试

新增：

```text
tests/test_current_experiment.py
```

测试内容：

- 配置加载。
- 缺字段配置报错。
- 用临时合成图片/短视频跑工具。
- 生成 `frame_features.csv`。
- 生成 `state_summary.csv`。

验收标准：

```bash
pytest tests/test_current_experiment.py -q
pytest -q
```

全部通过。

## 阶段 2：基础图表增强

目标：在 CSV 基础上生成最关键的对比图，帮助直接观察差异。

### 2.1 依赖策略

优先使用现有依赖。如果项目环境已有 `matplotlib`，直接使用。

如果没有 `matplotlib`：

- 工具仍然可以只输出 CSV。
- 图表生成功能可跳过，并打印友好提示。
- 不让缺图表依赖影响 MVP 数据导出。

### 2.2 生成时间曲线图

输出：

```text
figures/area_time_compare.png
figures/width_time_compare.png
figures/height_time_compare.png
figures/deviation_time_compare.png
```

图表规则：

- 三个状态三种颜色。
- 横轴为时间 `time_s`。
- 纵轴为指标值。
- 多视频情况下，第一版可以画状态均值曲线；也可以画每个视频淡色曲线 + 状态均值粗线。

验收标准：

- 图表文件生成。
- 图例包含三种状态。
- 曲线能看出状态变化趋势。

### 2.3 生成箱线图

输出：

```text
figures/area_boxplot.png
figures/width_boxplot.png
figures/height_boxplot.png
figures/area_cv_boxplot.png
```

用途：

- 比较三种状态的分布差异。
- 看电流增加是否整体面积更大。
- 看电流减少是否整体面积更小。

验收标准：

- 每张图包含三组箱线。
- 状态标签清晰。

### 2.4 生成散点图

输出：

```text
figures/area_width_scatter.png
figures/area_deviation_scatter.png
```

用途：

- 看三种状态是否在特征空间中分离。
- 为后续状态判别规则提供依据。

验收标准：

- 三种状态颜色不同。
- 横纵轴和单位清晰。

## 阶段 3：Markdown 报告增强

目标：自动生成一份初步分析报告。

### 3.1 生成 `report.md`

报告结构：

```text
# 电流状态熔池对比分析报告

## 实验信息
## 数据概况
## 三状态统计汇总
## 单状态变化趋势
## 三状态差异对比
## 关键观察
## 输出文件索引
```

### 3.2 自动写入统计结论

根据 `state_summary.csv` 自动生成描述：

- 电流增加相对正常的面积变化百分比。
- 电流减少相对正常的面积变化百分比。
- 宽度变化百分比。
- 面积 CV 变化。
- NG 比例变化。

示例：

```text
相较正常状态，current_up 的平均熔池面积增加 18.6%，平均宽度增加 12.3%。
相较正常状态，current_down 的平均熔池面积降低 15.2%，平均宽度降低 9.8%。
```

### 3.3 插入图表引用

在报告中引用：

```markdown
![面积时间曲线](figures/area_time_compare.png)
![面积箱线图](figures/area_boxplot.png)
```

验收标准：

- 打开 `report.md` 能看到完整分析结构。
- 报告中包含 CSV 汇总表路径和图表路径。

## 阶段 4：采样与稳定区间增强

目标：支持不同视频长度、帧率和起止阶段不一致的情况。

### 4.1 支持稳定区间截取

配置：

```json
{
  "analysis": {
    "stable_start_s": 1.0,
    "stable_end_s": 6.0
  }
}
```

实现：

- 只分析指定时间范围内的帧。
- 跳过起弧、收弧和不稳定阶段。

验收标准：

- `frame_features.csv` 中的 `time_s` 只落在指定范围内。

### 4.2 支持统一采样帧率

配置：

```json
{
  "analysis": {
    "sample_fps": 10
  }
}
```

实现：

- 原视频 30 fps 时，每 3 帧取 1 帧。
- 原视频 60 fps 时，每 6 帧取 1 帧。
- 避免不同视频帧率导致样本量差异过大。

验收标准：

- 每秒分析帧数接近配置值。
- 输出中记录原始 fps 和采样 fps。

### 4.3 支持帧数限制

工具参数：

```bash
python tools/analyze_current_experiment.py config/current_experiment.json --limit-frames 300
```

用途：

- 快速调试。
- 初期验证算法。

验收标准：

- 每个视频最多处理指定帧数。

## 阶段 5：多熔池与亮度指标增强

目标：利用现有多熔池结果和图像亮度信息增强区分能力。

### 5.1 多熔池字段

如果 `FrameProcessResult.pool_instances` 存在：

- 第一版记录主熔池。
- 增强版可记录每个 `pool_id` 的独立行。

两种输出策略：

1. `frame_features.csv` 只放主熔池。
2. 新增 `pool_features.csv`，每帧每个熔池一行。

建议增强版采用第 2 种：

```text
pool_features.csv
```

字段：

```text
frame_number
pool_id
area_px
area_mm2
aspect_ratio
center_x
center_y
centroid_offset_px
left_right_area_diff_px2
area_fluctuation_percent
```

### 5.2 亮度指标

对熔池 mask 区域计算：

- 平均亮度
- 最大亮度
- 亮度标准差
- 过曝比例

注意：

- 亮度指标必须建立在相同曝光、相同增益条件下。
- 报告中需要提示亮度指标的前提条件。

验收标准：

- `frame_features.csv` 中包含亮度相关字段。
- 无 mask 或无检测时字段为空或为 0，并标记 `no_detection_flag`。

## 阶段 6：判别规则增强

目标：在已有统计结果基础上输出初步状态判别建议，不训练复杂模型。

### 6.1 基于正常状态建立基准范围

以 `normal` 为基准：

```text
area_normal_mean
area_normal_std
width_normal_mean
width_normal_std
```

定义：

```text
面积上限 = normal_mean + 2 * normal_std
面积下限 = normal_mean - 2 * normal_std
```

### 6.2 生成状态差异评分

示例：

```text
current_up_score =
  area_increase_z +
  width_increase_z +
  overexposure_increase_z

current_down_score =
  area_decrease_z +
  width_decrease_z +
  weak_detection_ratio
```

### 6.3 输出建议规则

报告中自动生成：

```text
若 area_mean > normal_area_mean + 2 * normal_area_std，且 width_mean 同时升高，可判定为电流偏大倾向。
若 area_mean < normal_area_mean - 2 * normal_area_std，且 width_mean 同时降低，可判定为电流偏小倾向。
```

验收标准：

- 报告包含基准范围。
- 报告包含每个状态相对正常的变化百分比。
- 报告包含初步判别规则。

## 阶段 7：工程化增强

目标：让工具更可靠、更适合重复实验。

### 7.1 错误处理

处理：

- 视频无法打开。
- 视频无有效帧。
- 某帧检测失败。
- 某状态目录为空。
- 图表依赖缺失。

要求：

- 单个视频失败不影响整个实验。
- 失败信息进入 `errors.csv` 或 `report.md`。

### 7.2 输出元数据

新增：

```text
run_metadata.json
```

记录：

- 运行时间
- 软件版本
- 配置文件路径
- 输入视频列表
- 输出目录
- 模型版本
- 标定版本
- 配方版本

### 7.3 可复现命令记录

在报告中写入：

```text
python tools/analyze_current_experiment.py config/current_experiment.json
```

验收标准：

- 每次实验输出可以追溯配置、输入和软件版本。

## 阶段 8：可选高级增强

这些不进入第一轮实现，等工具稳定后再考虑。

### 8.1 状态分类模型

基于 `frame_features.csv` 或窗口特征训练：

- Logistic Regression
- Random Forest
- SVM
- XGBoost

输入特征：

- 面积均值
- 宽度均值
- 长度均值
- 面积 CV
- 偏移均值
- 过曝比例

输出：

- `normal`
- `current_up`
- `current_down`

### 8.2 时间窗口特征

将每 1 秒或每 30 帧作为一个样本：

```text
window_features.csv
```

字段：

- 窗口起止时间
- 面积均值/标准差/CV
- 宽度均值/标准差
- 偏移均值/标准差
- NG 比例

这样更适合做状态识别，而不是逐帧识别。

### 8.3 交互式 HTML 报告

使用 Plotly 生成交互式图表：

- 可缩放时间曲线
- 可隐藏/显示状态
- 鼠标悬停查看帧号和指标

该增强不影响基础 Markdown 报告。

## 推荐实现顺序总览

```text
1. 配置模板
2. 配置加载与校验
3. 视频路径收集
4. 复用 OfflineDetectionPipeline 逐帧处理
5. 导出 frame_features.csv
6. 生成 video_summary.csv / state_summary.csv
7. 新增命令行工具入口
8. 补 MVP 测试
9. 增加基础图表
10. 增加 Markdown 报告
11. 增加稳定区间和采样帧率
12. 增加亮度、多熔池、判别规则
13. 增加工况分类模型等高级能力
```

## 第一轮交付范围建议

第一轮只做 MVP：

- `config/current_experiment.example.json`
- `src/analysis/current_experiment.py`
- `tools/analyze_current_experiment.py`
- `frame_features.csv`
- `video_summary.csv`
- `state_summary.csv`
- `tests/test_current_experiment.py`

不做：

- UI 集成
- 机器学习分类
- 复杂交互式图表
- 大量报告自动结论

第一轮完成后，就可以拿三类真实视频跑出数据，看面积、宽度、高度、偏移和稳定性是否已经能区分三种电流状态。

