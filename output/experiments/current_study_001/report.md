# 电流状态熔池对比分析报告

**实验ID:** `current_study_001`
**生成时间:** 2026-07-01 01:25:45 UTC

## 1. 实验信息

| 状态 | 标签 | 输入目录 |
|------|------|----------|
| `normal` | 正常电流 | `D:\program\MeltPoolAnalyzer\data\experiments\current_study\normal` |
| `current_up` | 电流增加 | `D:\program\MeltPoolAnalyzer\data\experiments\current_study\current_up` |
| `current_down` | 电流减少 | `D:\program\MeltPoolAnalyzer\data\experiments\current_study\current_down` |

### 分析参数

| 参数 | 值 |
|------|----|
| 稳定区间起始 | 0.0 |
| 稳定区间结束 | 未设置 |
| 采样帧率 | 原始帧率 |
| 帧数限制 | 无限制 |

### 输入文件

- **normal** (5 个文件):
  - `正常电流` — 782 帧, 782 GOOD / 0 WARNING / 0 NG
  - `正常电流` — 819 帧, 819 GOOD / 0 WARNING / 0 NG
  - `正常电流` — 807 帧, 807 GOOD / 0 WARNING / 0 NG
  - `正常电流` — 821 帧, 809 GOOD / 12 WARNING / 0 NG
  - `正常电流` — 806 帧, 806 GOOD / 0 WARNING / 0 NG
- **current_up** (5 个文件):
  - `电流增加` — 808 帧, 808 GOOD / 0 WARNING / 0 NG
  - `电流增加` — 813 帧, 810 GOOD / 3 WARNING / 0 NG
  - `电流增加` — 915 帧, 915 GOOD / 0 WARNING / 0 NG
  - `电流增加` — 770 帧, 770 GOOD / 0 WARNING / 0 NG
  - `电流增加` — 777 帧, 777 GOOD / 0 WARNING / 0 NG
- **current_down** (5 个文件):
  - `电流减少` — 785 帧, 785 GOOD / 0 WARNING / 0 NG
  - `电流减少` — 766 帧, 766 GOOD / 0 WARNING / 0 NG
  - `电流减少` — 798 帧, 798 GOOD / 0 WARNING / 0 NG
  - `电流减少` — 741 帧, 741 GOOD / 0 WARNING / 0 NG
  - `电流减少` — 793 帧, 714 GOOD / 79 WARNING / 0 NG

## 2. 数据概况

- **总处理帧数:** 12001
- **视频文件数:** 15

## 3. 三状态统计汇总

| 指标 | normal | current_up | current_down |
|------|--------|------------|--------------|
| 帧数 | 4035.0 | 4083.0 | 3883.0 |
| GOOD比例 | 0.9970 | 0.9993 | 0.9797 |
| WARNING比例 | 0.0030 | 0.000735 | 0.0203 |
| NG比例 | 0.000000 | 0.000000 | 0.000000 |
| 面积均值 (px²) | 49546 | 41798 | 53434 |
| 面积标准差 | 12000 | 13604 | 18330 |
| 面积变异系数 | 0.2422 | 0.3255 | 0.3430 |
| 宽度均值 (px) | 176.3 | 165.0 | 183.9 |
| 宽度标准差 | 25.77 | 26.75 | 26.83 |
| 高度均值 (px) | 358.5 | 319.2 | 368.5 |
| 高度标准差 | 70.28 | 65.20 | 99.80 |
| 长宽比均值 | 2.06 | 1.95 | 2.00 |
| 偏移绝对值均值 (px) | 61.24 | 54.29 | 57.64 |
| 过曝比例均值 | 0.0363 | 0.0302 | 0.0340 |

## 4. 三状态差异对比

### 电流增加 (`current_up`) 相对 normal 基准


### 电流减少 (`current_down`) 相对 normal 基准



## 5. 关键观察

- **电流增加:** 相较正常状态，平均熔池面积减小 15.6%。
- **电流减少:** 相较正常状态，平均熔池面积增大 7.8%。
- **电流增加:** 相较正常状态，平均熔池宽度减小 6.4%。
- **电流减少:** 相较正常状态，平均熔池宽度增大 4.3%。
- **电流增加:** 面积变异系数 波动更大（CV: 0.3255 vs normal: 0.2422）。
- **电流减少:** 面积变异系数 波动更大（CV: 0.3430 vs normal: 0.2422）。
- **电流增加:** NG 比例极低 (0.0%)，过程稳定。
- **电流减少:** NG 比例极低 (0.0%)，过程稳定。

## 6. 判别规则建议

### 正常状态基准范围

以 `normal` 状态为基准，计算 ±2σ 范围：

- **面积均值:** 25545 – 73546
- **宽度均值:** 124.8 – 227.9
- **高度均值:** 217.9 – 499.0

### 判别建议

#### 电流增加（current_up）

- ➡ **面积均值** (41798) 在 normal 基准范围内
- ➡ **宽度均值** (165.0) 在 normal 基准范围内

#### 电流减少（current_down）

- ➡ **面积均值** (53434) 在 normal 基准范围内
- ➡ **宽度均值** (183.9) 在 normal 基准范围内

### 综合判别规则

```text
若 area_mean > 73546，且 width_mean 同时升高，可判定为电流偏大倾向。
若 area_mean < 25545，且 width_mean 同时降低，可判定为电流偏小倾向。
```


## 7. 图表

### Area Time Compare

![area_time_compare](figures/area_time_compare.png)

### Width Time Compare

![width_time_compare](figures/width_time_compare.png)

### Height Time Compare

![height_time_compare](figures/height_time_compare.png)

### Deviation Time Compare

![deviation_time_compare](figures/deviation_time_compare.png)

### Area Boxplot

![area_boxplot](figures/area_boxplot.png)

### Width Boxplot

![width_boxplot](figures/width_boxplot.png)

### Height Boxplot

![height_boxplot](figures/height_boxplot.png)

### Area Cv Boxplot

![area_cv_boxplot](figures/area_cv_boxplot.png)

### Area Width Scatter

![area_width_scatter](figures/area_width_scatter.png)

### Area Deviation Scatter

![area_deviation_scatter](figures/area_deviation_scatter.png)

## 9. 输出文件索引

| 文件 | 路径 |
|------|------|
| 逐帧特征 | `frame_features.csv` |
| 视频汇总 | `video_summary.csv` |
| 状态汇总 | `state_summary.csv` |
| 图表目录 | `figures/` |
| 本报告 | `report.md` |
| 运行元数据 | `run_metadata.json` |

## 10. 复现命令

```bash
python tools/analyze_current_experiment.py config/current_experiment.json
```
