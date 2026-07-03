"""Historical inspection record browser."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.data.export import export_records_to_csv


class HistoryPage(QWidget):
    """Query and export historical inspection records."""

    def __init__(self, db_path: str = "output/database/meltpool.db", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path = Path(db_path)
        self._setup_ui()
        self._refresh()

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # --- filter bar ---
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("从:"))
        self._date_from = QDateEdit()
        self._date_from.setDate(datetime.now().date() - timedelta(days=7))
        filter_row.addWidget(self._date_from)

        filter_row.addWidget(QLabel("至:"))
        self._date_to = QDateEdit()
        self._date_to.setDate(datetime.now().date())
        filter_row.addWidget(self._date_to)

        filter_row.addWidget(QLabel("状态:"))
        self._status_filter = QComboBox()
        self._status_filter.addItems(["全部", "GOOD", "WARNING", "NG", "ERROR"])
        filter_row.addWidget(self._status_filter)

        self._btn_query = QPushButton("查询")
        self._btn_query.clicked.connect(self._refresh)
        filter_row.addWidget(self._btn_query)
        filter_row.addStretch()

        # --- table ---
        self._table = QTableWidget()
        self._table.setColumnCount(12)
        self._table.setHorizontalHeaderLabels([
            "时间", "帧号", "状态", "宽度(px)", "高度(px)", "面积(px²)",
            "偏差(px)", "置信度", "中心X", "中心Y", "异常码", "模型版本",
        ])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._table.setSortingEnabled(True)
        self._table.setAlternatingRowColors(True)

        # --- export buttons ---
        btn_row = QHBoxLayout()
        self._btn_csv = QPushButton("导出 CSV")
        self._btn_csv.clicked.connect(self._export_csv)
        self._lbl_count = QLabel("共 0 条记录")
        btn_row.addWidget(self._lbl_count)
        btn_row.addStretch()
        btn_row.addWidget(self._btn_csv)

        layout.addLayout(filter_row)
        layout.addWidget(self._table, 1)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    def _refresh(self) -> None:
        date_from = self._date_from.date().toString(Qt.DateFormat.ISODate)
        date_to = self._date_to.date().toString(Qt.DateFormat.ISODate) + "T23:59:59"
        status = self._status_filter.currentText()

        if not self._db_path.exists():
            self._table.setRowCount(0)
            self._lbl_count.setText("数据库文件不存在")
            return

        try:
            conn = sqlite3.connect(str(self._db_path))
            conn.row_factory = sqlite3.Row
        except Exception as exc:
            self._lbl_count.setText(f"无法连接数据库: {exc}")
            return

        with conn:
            query = "SELECT * FROM inspection_records WHERE timestamp BETWEEN ? AND ?"
            params = [date_from, date_to]
            if status != "全部":
                query += " AND status = ?"
                params.append(status)
            query += " ORDER BY timestamp DESC LIMIT 2000"

            try:
                rows = list(conn.execute(query, params))
            except Exception:
                rows = []

        self._table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            data = dict(row)
            for j, key in enumerate([
                "timestamp", "frame_number", "status", "width_px", "height_px",
                "area_px", "deviation_px", "confidence", "center_x", "center_y",
                "anomaly_codes", "model_version",
            ]):
                val = data.get(key, "")
                item = QTableWidgetItem(str(val) if val is not None else "-")
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self._table.setItem(i, j, item)

        self._table.resizeColumnsToContents()
        self._lbl_count.setText(f"共 {len(rows)} 条记录")

    # ------------------------------------------------------------------
    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", "output/exports/records.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            export_records_to_csv(self._db_path, path)
            QMessageBox.information(self, "导出完成", f"已保存到:\n{path}")
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", str(exc))
