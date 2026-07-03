"""Data export helpers."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def export_records_to_csv(db_path: str | Path, csv_path: str | Path) -> None:
    """Export the legacy inspection_records table to CSV."""
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn, Path(csv_path).open("w", newline="", encoding="utf-8-sig") as f:
        cursor = conn.execute("SELECT * FROM inspection_records ORDER BY timestamp")
        writer = csv.writer(f)
        writer.writerow([description[0] for description in cursor.description])
        writer.writerows(cursor.fetchall())


def export_pool_instances_to_csv(db_path: str | Path, csv_path: str | Path) -> None:
    """Export the multi-pool inspection_pool_instances table to CSV."""
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn, Path(csv_path).open("w", newline="", encoding="utf-8-sig") as f:
        cursor = conn.execute("SELECT * FROM inspection_pool_instances ORDER BY record_id, pool_id")
        writer = csv.writer(f)
        writer.writerow([description[0] for description in cursor.description])
        writer.writerows(cursor.fetchall())


def export_all_to_json(db_path: str | Path, json_path: str | Path) -> None:
    """Export inspection records and pool instances as a combined JSON file."""
    Path(json_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        records = [dict(row) for row in conn.execute("SELECT * FROM inspection_records ORDER BY timestamp")]
        conn.row_factory = sqlite3.Row
        instances = [dict(row) for row in conn.execute("SELECT * FROM inspection_pool_instances ORDER BY record_id, pool_id")]
    data = {
        "exported_at": datetime.now(UTC).isoformat(),
        "database_path": str(db_path),
        "total_records": len(records),
        "total_instances": len(instances),
        "records": records,
        "pool_instances": instances,
    }
    Path(json_path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

