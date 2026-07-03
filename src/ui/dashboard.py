"""Main industrial dashboard — composes all 5 UI regions and orchestrates data flow."""

from __future__ import annotations

import time
from collections import deque
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from src.data.database import Database
from src.pipeline.offline import (
    FrameProcessResult,
    OfflineDetectionPipeline,
    load_pipeline_config,
)
from src.ui.live_view import FrameSource
from src.ui.signal_bridge import UiDisplayData, UiSignalBridge
from src.ui.theme import (
    COLOR_BG,
    CHART_BUFFER_SIZE,
    METRICS_WIDTH,
    VIDEO_WIDTH,
)
from src.ui.widgets.chart_panel import ChartPanel
from src.ui.widgets.control_bar import ControlBar
from src.ui.widgets.metric_card import MetricCard
from src.ui.widgets.stability_gauge import StabilityGauge
from src.ui.widgets.top_bar import TopBar
from src.ui.widgets.video_panel import VideoPanel
from src.utils.monitor import PerformanceMonitor


class Dashboard(QWidget):
    """1920×1080 fixed-size industrial inspection dashboard.

    Composes TopBar, VideoPanel, MetricsPanel, ChartPanel, and ControlBar.
    Supports both offline (file) and realtime (camera) data sources.

    Signals:
        status_message: emitted with status bar text for the main window.
    """

    status_message = pyqtSignal(str)

    def __init__(
        self,
        version: str = "v1.0",
        source: str | None = None,
        database_path: str = "output/database/meltpool.db",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._version = version
        self._source_path = source
        self._database = Database(database_path)
        self._database.initialize()

        # Pipeline (offline mode)
        self._pipeline: OfflineDetectionPipeline | None = None
        self._frame_source: FrameSource | None = None
        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(33)  # ~30 FPS
        self._frame_timer.timeout.connect(self._process_next_frame)

        # Performance
        self._perf_monitor = PerformanceMonitor()
        self._perf_timer = QTimer(self)
        self._perf_timer.setInterval(1000)
        self._perf_timer.timeout.connect(self._update_perf)

        # Timing tracking
        self._last_frame_time: float | None = None
        self._fps_buffer: deque[float] = deque(maxlen=30)

        # Signal bridge (for realtime mode)
        self._signal_bridge = UiSignalBridge()
        self._signal_bridge.display_result.connect(self._on_display_result)
        self._signal_bridge.capture_error.connect(self._on_capture_error)
        self._signal_bridge.stats_updated.connect(self._on_stats_updated)
        self._signal_bridge.detection_finished.connect(self._on_detection_finished)

        # Running state
        self._running = False
        self._frame_count = 0

        self._build_ui()
        self._wire_control_bar()

        # Initialize pipeline
        self._init_pipeline()

        # Auto-start if source provided
        if source:
            self.start_offline(source)

    # ==================================================================
    # UI Construction
    # ==================================================================

    def _build_ui(self) -> None:
        """Assemble the 5-region dashboard layout."""
        self.setStyleSheet(f"background-color: {COLOR_BG};")

        # --- Top bar ---
        self.top_bar = TopBar(version=self._version)

        # --- Video panel ---
        self.video_panel = VideoPanel()

        # --- Right metrics ---
        self.card_area = MetricCard("Area", "px²")
        self.card_length = MetricCard("Length", "px")
        self.card_width = MetricCard("Width", "px")
        self.gauge_stability = StabilityGauge()

        metrics_layout = QVBoxLayout()
        metrics_layout.setContentsMargins(12, 12, 12, 12)
        metrics_layout.setSpacing(15)
        metrics_layout.addWidget(self.card_area)
        metrics_layout.addWidget(self.card_length)
        metrics_layout.addWidget(self.card_width)
        metrics_layout.addWidget(self.gauge_stability)
        metrics_layout.addStretch()

        # --- Chart ---
        self.chart_panel = ChartPanel()

        # --- Control bar ---
        self.control_bar = ControlBar()

        # --- Assemble ---
        # Row: Video | Metrics
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(0)
        body_row.addWidget(self.video_panel)
        body_row.addLayout(metrics_layout)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.top_bar)
        root.addLayout(body_row)
        root.addWidget(self.chart_panel)
        root.addWidget(self.control_bar)

    def _wire_control_bar(self) -> None:
        self.control_bar.start_clicked.connect(self._on_start_clicked)
        self.control_bar.stop_clicked.connect(self._on_stop_clicked)
        self.control_bar.reset_clicked.connect(self._on_reset_clicked)

    # ==================================================================
    # Pipeline Init
    # ==================================================================

    def _init_pipeline(self) -> None:
        """Create the offline detection pipeline."""
        try:
            config = load_pipeline_config()
            self._pipeline = OfflineDetectionPipeline(
                config=config,
                database=self._database,
                create_overlay=True,
                save_overlays=False,
            )
            self.top_bar.update_recipe(config.recipe_id)
            self.top_bar.update_model(config.model_version if hasattr(config, "model_version") else "YOLO11m-seg")
            self.status_message.emit("Pipeline initialized successfully")
        except Exception as exc:
            self._pipeline = None
            self.status_message.emit(f"Pipeline init failed: {exc}")
            self.top_bar.update_status("ERROR")

    # ==================================================================
    # Offline Playback Mode
    # ==================================================================

    def start_offline(self, source_path: str) -> None:
        """Begin offline playback from an image folder, video, or single image."""
        if self._running:
            self.stop()

        try:
            self._frame_source = FrameSource(source_path)
        except Exception as exc:
            self.status_message.emit(f"Source open failed: {exc}")
            return

        self._source_path = source_path
        self._frame_count = 0
        self._running = True
        self._last_frame_time = time.perf_counter()

        self._frame_timer.start()
        self._perf_timer.start()
        self.control_bar.set_running(True)
        self.top_bar.update_status("RUNNING")
        self.status_message.emit(f"Offline playback started: {source_path}")

    def stop(self) -> None:
        """Stop any active data source."""
        self._running = False
        self._frame_timer.stop()
        self._perf_timer.stop()

        if self._frame_source is not None:
            self._frame_source.close()
            self._frame_source = None

        self.control_bar.set_running(False)
        self.top_bar.update_status("IDLE")
        self._last_frame_time = None
        self.status_message.emit("Stopped")

    def reset(self) -> None:
        """Stop and clear all data displays."""
        self.stop()
        self._frame_count = 0
        self._fps_buffer.clear()
        self.chart_panel.clear()
        self.video_panel.clear()
        self.card_area.set_value(0.0)
        self.card_length.set_value(0.0)
        self.card_width.set_value(0.0)
        self.gauge_stability.set_value(0.0)
        self.top_bar.update_fps(0.0)
        self.top_bar.update_latency(0.0)
        self.top_bar.update_gpu(0.0)
        self.top_bar.update_status("IDLE")
        self.control_bar.set_status("IDLE")

    # ==================================================================
    # Frame Processing
    # ==================================================================

    def _process_next_frame(self) -> None:
        """Grabs next frame, runs pipeline, updates UI (offline mode)."""
        if not self._running or self._frame_source is None or self._pipeline is None:
            return

        ui_frame = self._frame_source.next_frame()
        if ui_frame is None:
            # End of source
            self.stop()
            self.status_message.emit("Playback finished")
            return

        self._frame_count += 1
        t_start = time.perf_counter()

        try:
            result: FrameProcessResult = self._pipeline.process_frame(
                ui_frame.image, ui_frame.frame_number
            )
        except Exception as exc:
            self.status_message.emit(f"Frame {self._frame_count} error: {exc}")
            return

        t_end = time.perf_counter()
        latency_ms = (t_end - t_start) * 1000.0

        # FPS
        if self._last_frame_time is not None:
            dt = t_end - self._last_frame_time
            if dt > 0:
                self._fps_buffer.append(1.0 / dt)
        self._last_frame_time = t_end

        # Update UI
        self._update_display(result, latency_ms, ui_frame.frame_number)

    def _update_display(
        self,
        result: FrameProcessResult,
        latency_ms: float,
        frame_number: int,
    ) -> None:
        """Push a processed frame result to all UI widgets."""
        geo = result.geometry

        # Video
        if result.overlay is not None:
            fps_str = f"{sum(self._fps_buffer) / len(self._fps_buffer):.0f}" if self._fps_buffer else "--"
            self.video_panel.update_overlay_info(
                fps=fps_str,
                latency=f"{latency_ms:.0f}ms",
                frame_id=str(frame_number),
            )
            self.video_panel.show_frame(result.overlay)

        # Metric cards
        self.card_area.set_value(geo.area_px)
        self.card_length.set_value(
            geo.height_px, "px"
        )  # height = length along weld
        self.card_width.set_value(geo.width_px, "px")

        # Stability gauge
        stability_val = result.record.extra.get("stability_cv", 0.0) if result.record.extra else 0.0
        # Convert CV to stability-like score (1 - CV, clamped)
        if isinstance(stability_val, (int, float)) and stability_val > 0:
            stability_score = max(0.0, min(1.0, 1.0 - stability_val))
        else:
            # Use confidence as proxy when stability not available
            stability_score = result.record.confidence
        self.gauge_stability.set_value(stability_score)

        # Chart
        self.chart_panel.push_data(
            area=geo.area_px,
            width=geo.width_px,
            stability=stability_score,
        )

        # Top bar
        if self._fps_buffer:
            avg_fps = sum(self._fps_buffer) / len(self._fps_buffer)
            self.top_bar.update_fps(avg_fps)
        self.top_bar.update_latency(latency_ms)
        self.top_bar.update_status(result.record.status.value)

        # Control bar status
        self.control_bar.set_status(result.record.status.value)

    # ==================================================================
    # Performance Monitoring
    # ==================================================================

    def _update_perf(self) -> None:
        """Poll system performance metrics."""
        snap = self._perf_monitor.snapshot()
        if snap.cpu_percent is not None:
            # Update GPU if available
            if snap.gpu_percent is not None:
                self.top_bar.update_gpu(snap.gpu_percent)

    # ==================================================================
    # Control Bar Slots
    # ==================================================================

    def _on_start_clicked(self) -> None:
        if self._source_path:
            self.start_offline(self._source_path)
        else:
            self.status_message.emit("No source configured. Use --source to specify.")

    def _on_stop_clicked(self) -> None:
        self.stop()

    def _on_reset_clicked(self) -> None:
        self.reset()
        # Re-initialize if we have a source
        if self._source_path:
            try:
                self._frame_source = FrameSource(self._source_path)
            except Exception:
                self._frame_source = None

    # ==================================================================
    # Signal Bridge Slots (Realtime Mode)
    # ==================================================================

    def _on_display_result(self, data: UiDisplayData) -> None:
        """Handle a realtime display result from the signal bridge."""
        # This mirrors _update_display but for UiDisplayData payloads
        if data.overlay is not None:
            self.video_panel.show_frame(data.overlay)
            self.video_panel.update_overlay_info(
                frame_id=str(data.frame_number),
            )

        self.card_area.set_value(data.area_px)
        self.card_width.set_value(data.width_px)
        self.card_length.set_value(data.height_px, "px")

        # Chart (stability from anomaly codes or default)
        stability = 1.0 if not data.anomaly_codes else 0.7
        self.chart_panel.push_data(data.area_px, data.width_px, stability)
        self.gauge_stability.set_value(stability)

        self.control_bar.set_status(data.status)

    def _on_capture_error(self, error_msg: str) -> None:
        self.status_message.emit(f"Capture error: {error_msg}")
        self.top_bar.update_status("ERROR")

    def _on_stats_updated(self, stats: dict) -> None:
        """Update performance displays from pipeline stats."""
        fps = stats.get("fps", 0)
        latency = stats.get("latency_ms", 0)
        if fps:
            self.top_bar.update_fps(fps)
        if latency:
            self.top_bar.update_latency(latency)

    def _on_detection_finished(self) -> None:
        self.stop()
        self.status_message.emit("Detection finished")

    # ==================================================================
    # Lifecycle
    # ==================================================================

    def close(self) -> None:
        """Clean shutdown."""
        self.stop()
        if self._frame_source is not None:
            self._frame_source.close()

    @property
    def signal_bridge(self) -> UiSignalBridge:
        """Expose signal bridge for realtime controller integration."""
        return self._signal_bridge
