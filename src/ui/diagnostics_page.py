"""System diagnostics and performance monitoring page."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.utils.diagnostics import create_diagnostic_bundle
from src.utils.monitor import PerformanceMonitor


class DiagnosticsPage(QWidget):
    """Live performance snapshot, database stats, log viewer, and diagnostic bundle export."""

    def __init__(self, db_path: str = "output/database/meltpool.db", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path = Path(db_path)
        self._monitor = PerformanceMonitor()
        self._setup_ui()

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh)

    # ------------------------------------------------------------------
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # --- performance group ---
        perf = QGroupBox("系统性能")
        perf_form = QFormLayout(perf)
        self._lbl_cpu = QLabel("--")
        self._lbl_mem = QLabel("--")
        self._lbl_disk = QLabel("--")
        self._lbl_gpu = QLabel("--")
        self._lbl_gpu_mem = QLabel("--")
        perf_form.addRow("CPU:", self._lbl_cpu)
        perf_form.addRow("内存:", self._lbl_mem)
        perf_form.addRow("磁盘剩余:", self._lbl_disk)
        perf_form.addRow("GPU 利用率:", self._lbl_gpu)
        perf_form.addRow("GPU 显存:", self._lbl_gpu_mem)

        # --- database stats ---
        dbg = QGroupBox("数据库状态")
        db_form = QFormLayout(dbg)
        self._lbl_db_path = QLabel(str(self._db_path))
        self._lbl_db_size = QLabel("--")
        self._lbl_db_records = QLabel("--")
        db_form.addRow("路径:", self._lbl_db_path)
        db_form.addRow("文件大小:", self._lbl_db_size)
        db_form.addRow("检测记录数:", self._lbl_db_records)

        # --- diagnostic bundle ---
        self._btn_diag = QPushButton("生成诊断包")
        self._btn_diag.clicked.connect(self._create_diagnostic)

        # --- log viewer ---
        log_group = QGroupBox("最近日志")
        log_layout = QVBoxLayout(log_group)
        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setMaximumBlockCount(500)
        self._log_view.setStyleSheet("background: #111; color: #ddd; font-family: Consolas, monospace;")
        log_layout.addWidget(self._log_view)

        top_row = QHBoxLayout()
        top_row.addWidget(perf, 1)
        top_row.addWidget(dbg, 1)

        layout.addLayout(top_row)
        layout.addWidget(self._btn_diag)
        layout.addWidget(log_group, 1)

    # ------------------------------------------------------------------
    def _refresh(self) -> None:
        snap = self._monitor.snapshot()
        self._lbl_cpu.setText(
            f"{snap.cpu_percent:.1f}%" if snap.cpu_percent is not None else "N/A"
        )
        self._lbl_mem.setText(
            f"{snap.memory_percent:.1f}%" if snap.memory_percent is not None else "N/A"
        )
        self._lbl_disk.setText(
            f"{snap.disk_free_gb:.1f} GB" if snap.disk_free_gb is not None else "N/A"
        )
        self._lbl_gpu.setText(
            f"{snap.gpu_percent:.0f}%" if snap.gpu_percent is not None else "N/A"
        )
        self._lbl_gpu_mem.setText(
            f"{snap.gpu_memory_percent:.1f}%" if snap.gpu_memory_percent is not None else "N/A"
        )

        # Database stats
        if self._db_path.exists():
            size_mb = self._db_path.stat().st_size / (1024 * 1024)
            self._lbl_db_size.setText(f"{size_mb:.1f} MB")

    def update_db_stats(self, record_count: int) -> None:
        self._lbl_db_records.setText(str(record_count))

    def append_log_line(self, line: str) -> None:
        self._log_view.appendPlainText(line.strip())

    def _create_diagnostic(self) -> None:
        try:
            bundle = create_diagnostic_bundle()
            QMessageBox.information(self, "诊断包", f"已生成:\n{bundle}")
        except Exception as exc:
            QMessageBox.warning(self, "生成失败", str(exc))

    # ------------------------------------------------------------------
    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        self._timer.start()
        self._refresh()

    def hideEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().hideEvent(event)
        self._timer.stop()
