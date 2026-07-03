PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS inspection_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    frame_number INTEGER,
    camera_id TEXT,
    recipe_id TEXT,
    width_px REAL,
    height_px REAL,
    area_px REAL,
    perimeter_px REAL,
    circularity REAL,
    aspect_ratio REAL,
    width_mm REAL,
    height_mm REAL,
    area_mm2 REAL,
    center_x REAL,
    center_y REAL,
    deviation_px REAL,
    deviation_mm REAL,
    deviation_direction TEXT,
    confidence REAL,
    status TEXT NOT NULL,
    anomaly_codes TEXT,
    software_version TEXT,
    model_version TEXT,
    calibration_version TEXT,
    recipe_version TEXT,
    screenshot_path TEXT,
    video_clip_path TEXT
);

CREATE INDEX IF NOT EXISTS idx_records_timestamp ON inspection_records(timestamp);
CREATE INDEX IF NOT EXISTS idx_records_status ON inspection_records(status);
CREATE INDEX IF NOT EXISTS idx_records_recipe ON inspection_records(recipe_id);

CREATE TABLE IF NOT EXISTS inspection_pool_instances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL,
    frame_number INTEGER,
    pool_id INTEGER NOT NULL,
    confidence REAL,
    status TEXT NOT NULL,
    area_px REAL,
    area_mm2 REAL,
    aspect_ratio REAL,
    center_x REAL,
    center_y REAL,
    centroid_offset_px REAL,
    centroid_offset_mm REAL,
    left_right_area_diff_px2 REAL,
    left_right_area_diff_mm2 REAL,
    area_sliding_variance REAL,
    area_fluctuation_percent REAL,
    FOREIGN KEY(record_id) REFERENCES inspection_records(id)
);

CREATE INDEX IF NOT EXISTS idx_pool_instances_record ON inspection_pool_instances(record_id);
CREATE INDEX IF NOT EXISTS idx_pool_instances_frame ON inspection_pool_instances(frame_number);

CREATE TABLE IF NOT EXISTS recipe (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    name TEXT NOT NULL,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calibration (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    level TEXT NOT NULL,
    event_type TEXT NOT NULL,
    event_data TEXT
);

CREATE TABLE IF NOT EXISTS config_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    config_file TEXT NOT NULL,
    field_path TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    operator TEXT DEFAULT 'SYSTEM'
);
