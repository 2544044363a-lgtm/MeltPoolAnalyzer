# 模型版本记录

| 版本 | 模型 | mAP50 | 训练日期 | 数据集 | 备注 |
|------|------|-------|----------|--------|------|
| v1.0 | YOLOv8nD-seg | -- | 2025-06 | meltpool-combined-v1 | 初始模型，待评估后更新指标 |

## 模型文件

| 文件 | 大小 | SHA256 | 用途 |
|------|------|--------|------|
| yolov8nD.pt | 52.3 MB | ac3035bf... | PyTorch 原始模型（开发调试） |
| yolov8nD.onnx | 104.1 MB | 6aa69d59... | ONNX 导出（工业交付推理） |

## 模型信息

- 架构: YOLOv8nD-seg
- 输入尺寸: 640×640
- 类别: melt_pool (熔池)
- 任务: 实例分割

## 导出命令参考

```bash
# ONNX 导出
yolo export model=yolov8nD.pt format=onnx imgsz=640

# TensorRT 导出（可选，需 NVIDIA GPU）
yolo export model=yolov8nD.pt format=engine imgsz=640
```

## 版本清单

详见 `manifest.json`
