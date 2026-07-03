"""SQLite data access helpers."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.types import DetectionRecord, PoolInstance


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        schema_path = Path(__file__).with_name("schema.sql")
        with self.connect() as conn:
            conn.executescript(schema_path.read_text(encoding="utf-8"))

    def insert_detection(self, record: DetectionRecord) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO inspection_records (
                    timestamp, frame_number, camera_id, recipe_id,
                    width_px, height_px, area_px, perimeter_px, circularity, aspect_ratio,
                    width_mm, height_mm, area_mm2, center_x, center_y,
                    deviation_px, deviation_mm, deviation_direction,
                    confidence, status, anomaly_codes,
                    software_version, model_version, calibration_version, recipe_version,
                    screenshot_path, video_clip_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.timestamp,
                    record.frame_number,
                    record.camera_id,
                    record.recipe_id,
                    record.geometry.width_px,
                    record.geometry.height_px,
                    record.geometry.area_px,
                    record.geometry.perimeter_px,
                    record.geometry.circularity,
                    record.geometry.aspect_ratio,
                    record.geometry.width_mm,
                    record.geometry.height_mm,
                    record.geometry.area_mm2,
                    record.geometry.center_x,
                    record.geometry.center_y,
                    record.deviation.signed_deviation_px if record.deviation else None,
                    record.deviation.signed_deviation_mm if record.deviation else None,
                    record.deviation.direction if record.deviation else None,
                    record.confidence,
                    record.status.value,
                    json.dumps(record.anomaly_codes, ensure_ascii=False),
                    record.software_version,
                    record.model_version,
                    record.calibration_version,
                    record.recipe_version,
                    record.screenshot_path,
                    record.video_clip_path,
                ),
            )
            return int(cursor.lastrowid)

    def count_records(self) -> int:
        with self.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM inspection_records").fetchone()[0])

    def insert_pool_instances(self, record_id: int, frame_number: int, instances: tuple[PoolInstance, ...]) -> None:
        if not instances:
            return
        rows = []
        for instance in instances:
            geo = instance.geometry
            metrics = instance.metrics
            rows.append(
                (
                    record_id,
                    frame_number,
                    instance.pool_id,
                    instance.confidence,
                    instance.status.value,
                    geo.area_px,
                    geo.area_mm2,
                    geo.aspect_ratio,
                    geo.center_x,
                    geo.center_y,
                    metrics.centroid_offset_px,
                    metrics.centroid_offset_mm,
                    metrics.left_right_area_diff_px2,
                    metrics.left_right_area_diff_mm2,
                    metrics.area_sliding_variance,
                    metrics.area_fluctuation_percent,
                )
            )
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO inspection_pool_instances (
                    record_id, frame_number, pool_id, confidence, status,
                    area_px, area_mm2, aspect_ratio, center_x, center_y,
                    centroid_offset_px, centroid_offset_mm,
                    left_right_area_diff_px2, left_right_area_diff_mm2,
                    area_sliding_variance, area_fluctuation_percent
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
