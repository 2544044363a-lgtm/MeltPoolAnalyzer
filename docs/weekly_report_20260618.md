# 周报 — 熔池智能测量与分析系统

**周期：** 2026.06.15 ~ 2026.06.18  
**项目：** MeltPoolAnalyzer 工业交付版

---

## 本周完成

### 1. 项目骨架搭建
- 创建完整目录结构（7 层架构，`src/` 下 8 个子模块）
- 编写 5 份配置模板：`camera_config.json`、`calibration.json`、`recipe.json`、`model_config.json`、`system_config.json`
- `requirements.txt` 依赖锁定（PyQt6 / OpenCV / Ultralytics / ONNX Runtime 等）

### 2. 后端全链路实现
- **设备接入层** — `BaseCamera` 抽象基类 + 海康 MVS / Basler / OpenCV / 视频回放 四种适配器
- **图像处理层** — ROI 裁剪、去噪、过曝检测、畸变矫正
- **AI 推理层** — YOLO-Seg 推理（PyTorch/ONNX/TensorRT 三后端）+ 阈值回退
- **测量分析层** — 旋转矩形几何、焊缝偏差、卡尔曼/滑动平均滤波
- **稳定性与异常层** — 滑动窗口统计、突变检测、连续异常计数
- **判定报警层** — 规则引擎（GOOD / WARNING / NG + 异常码）
- **数据管理层** — SQLite WAL 模式批量写入、CSV 导出、按天滚动日志
- **管道调度** — 有界队列采集→推理→测量→存储四线程 + 丢帧保护

### 3. UI 界面（PyQt6 纯代码）
- 5-Tab 主窗口：实时检测 / 参数设置 / 标定 / 历史查询 / 诊断
- 线程安全信号桥 `UiSignalBridge`
- 参数设置页支持在线编辑 4 类配置并热保存
- 标定页支持加载/验证/焊缝线预览画布
- 历史查询页支持日期+状态过滤、CSV 导出
- 诊断页支持系统性能快照、日志查看、诊断包一键导出

### 4. 数据集准备
- 从 WAAMViD（500 张）+ merged_dataset（700 张）合成 1200 张熔池数据集
- 重新整理至 1420 张，按 8:2 打乱划分 train/val，labels 一一对应

### 5. 测试
- 52 个单元/集成测试全部通过
- CLI 离线/实时/导出三种模式验证通过

## 待推进

- YOLO 模型文件放入 `models/` 并配置 ONNX 导出
- 工业相机实测联调
- Nuitka EXE 打包
- 8h 连续运行稳定性验证

## 风险

- 模型文件尚未接入，当前推理走阈值回退
- 工业相机 SDK 待现场适配
