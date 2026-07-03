"""Industrial console reporter — dark-theme styled terminal output for --no-ui mode.

Uses the ``rich`` library to render structured output that mirrors the
PyQt6 dashboard aesthetic: header bar, metric cards, status panels, and
color-coded judgments.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any

from rich.box import ROUNDED
from rich.columns import Columns
from rich.console import Console, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.ui.theme import (
    COLOR_ACCENT_GREEN,
    COLOR_BLUE,
    COLOR_BORDER,
    COLOR_CHART_AREA,
    COLOR_CHART_STABILITY,
    COLOR_CHART_WIDTH,
    COLOR_GAUGE_GREEN,
    COLOR_GAUGE_RED,
    COLOR_GAUGE_YELLOW,
    COLOR_START_GREEN,
    COLOR_STOP_RED,
    COLOR_TEXT_SECONDARY,
)


# Rich colour palette — mapped 1:1 from theme.py hex tokens.
PALETTE = {
    "bg": "#0B0F14",
    "surface": "#121826",
    "card": "#151C25",
    "border": COLOR_BORDER,
    "accent": COLOR_ACCENT_GREEN,
    "green": COLOR_GAUGE_GREEN,
    "yellow": COLOR_GAUGE_YELLOW,
    "red": COLOR_GAUGE_RED,
    "start": COLOR_START_GREEN,
    "stop": COLOR_STOP_RED,
    "muted": COLOR_TEXT_SECONDARY,
    "chart_area": COLOR_CHART_AREA,
    "chart_width": COLOR_CHART_WIDTH,
    "chart_stability": COLOR_CHART_STABILITY,
    "blue": COLOR_BLUE,
    "white": "#E0E0E0",
}


# ======================================================================
# Helpers
# ======================================================================


def _status_color(status: str) -> str:
    return {
        "GOOD": PALETTE["green"],
        "WARNING": PALETTE["yellow"],
        "NG": PALETTE["red"],
        "ERROR": PALETTE["red"],
        "RUNNING": PALETTE["green"],
        "IDLE": PALETTE["muted"],
    }.get(status, PALETTE["muted"])


def _status_badge(status: str) -> Text:
    """Return a Rich Text object for inline status display."""
    c = _status_color(status)
    return Text(f" {status} ", style=f"bold {c}")


# ======================================================================
# Structured Result
# ======================================================================


@dataclass
class FrameReport:
    """Per-frame telemetry to present in the console."""
    frame_number: int
    area_px: float
    width_px: float
    height_px: float
    confidence: float
    stability: float
    deviation_px: float
    latency_ms: float
    status: str
    anomaly_codes: list[str]


# ======================================================================
# IndustrialConsole
# ======================================================================


class IndustrialConsole:
    """Dark-theme industrial console renderer.

    Produces rich terminal output that mirrors the MeltPoolAnalyzer
    PyQt6 dashboard: header bar, metric cards, status panels.
    """

    def __init__(self, out: Any = None) -> None:
        # Force Windows console to UTF-8 codepage so box-drawing glyphs work.
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.kernel32.SetConsoleCP(65001)
                ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            except Exception:
                pass
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

        self.rich = Console(file=out or sys.stdout, force_terminal=True, color_system="truecolor")
        self._frame_count = 0

    # ------------------------------------------------------------------
    # Header
    # ------------------------------------------------------------------

    def print_header(
        self,
        version: str,
        source: str | None = None,
        recipe: str | None = None,
        model: str | None = None,
    ) -> None:
        """Print the industrial top-bar header."""
        left = Text()
        left.append("● ", style=PALETTE["green"])
        left.append("MELTPOOL ANALYZER ", style="bold white")
        left.append(version, style=PALETTE["muted"])

        parts: list[str] = []
        parts.append(f"SRC: {source or 'N/A'}")
        if recipe:
            parts.append(f"RCP: {recipe}")
        if model:
            parts.append(f"MDL: {model}")
        right = Text("  |  ".join(parts), style=PALETTE["muted"])

        self.rich.print()
        self.rich.print(Panel(
            Text.assemble(left, "    ", (right,)),
            box=ROUNDED,
            border_style=PALETTE["border"],
            padding=(0, 2),
        ))

    # ------------------------------------------------------------------
    # Single-Frame Detail
    # ------------------------------------------------------------------

    def print_single_frame(self, report: FrameReport, source: str) -> None:
        """Print a detailed single-frame inspection result."""
        # --- Metric cards in a row ---
        cards = Columns(
            [
                self._metric_card("AREA", report.area_px, "px^2", PALETTE["chart_area"]),
                self._metric_card("WIDTH", report.width_px, "px", PALETTE["chart_width"]),
                self._metric_card("LENGTH", report.height_px, "px", PALETTE["blue"]),
                self._gauge_card(report.stability),
            ],
            equal=True,
            expand=True,
        )
        self.rich.print(cards)

        # --- Detail table ---
        detail = Table(
            box=ROUNDED,
            border_style=PALETTE["border"],
            show_header=False,
            padding=(0, 2),
            expand=True,
        )
        detail.add_column(style=PALETTE["muted"], width=14)
        detail.add_column(style="white", ratio=1)
        detail.add_column(style=PALETTE["muted"], width=14)
        detail.add_column(style="white", ratio=1)

        anomaly_text = ", ".join(report.anomaly_codes) if report.anomaly_codes else "—"

        detail.add_row("Source", source, "Frame", f"#{report.frame_number}")
        detail.add_row("Confidence", f"{report.confidence:.4f}", "Deviation", f"{report.deviation_px:.1f} px")
        detail.add_row("Latency", f"{report.latency_ms:.1f} ms", "Stability", f"{report.stability:.3f}")
        detail.add_row("Anomalies", anomaly_text, "Status", _status_badge(report.status))

        self.rich.print(Panel(
            detail,
            box=ROUNDED,
            border_style=PALETTE["border"],
            title="INSPECTION RESULT",
            title_align="left",
        ))

    # ------------------------------------------------------------------
    # Batch Summary
    # ------------------------------------------------------------------

    def print_batch_summary(
        self,
        source: str,
        processed: int,
        saved: int,
        status_counts: dict[str, int],
        db_path: str,
        summary_path: str | None = None,
        elapsed_ms: float | None = None,
        overlay_dir: str | None = None,
    ) -> None:
        """Print end-of-batch summary panel."""
        # Stat row
        fps_str = f"{processed / (elapsed_ms / 1000):.1f}" if elapsed_ms and elapsed_ms > 0 else "N/A"

        stats = Columns(
            [
                self._stat_card("FRAMES", str(processed), PALETTE["accent"]),
                self._stat_card("SAVED", str(saved), PALETTE["blue"]),
                self._stat_card("AVG FPS", fps_str, PALETTE["chart_stability"]),
            ],
            equal=True,
            expand=True,
        )
        self.rich.print(stats)

        # Status distribution
        status_parts: list[str] = []
        for label in ("GOOD", "WARNING", "NG", "ERROR"):
            count = status_counts.get(label, 0)
            c = _status_color(label)
            status_parts.append(f"[bold {c}]{label}[/bold {c}]  [bold white]{count}[/bold white]")
        status_line = "    ".join(status_parts)

        self.rich.print(Panel(
            Text.from_markup(status_line),
            box=ROUNDED,
            border_style=PALETTE["border"],
            title="STATUS DISTRIBUTION",
            title_align="left",
            padding=(1, 2),
        ))

        # Paths
        path_lines = [f"DB:  {db_path}"]
        if summary_path:
            path_lines.append(f"SUM: {summary_path}")
        if overlay_dir:
            path_lines.append(f"OVL: {overlay_dir}")
        path_text = Text("\n", style=PALETTE["muted"]).join(
            Text(line, style=PALETTE["muted"]) for line in path_lines
        )
        self.rich.print(Panel(
            path_text,
            box=ROUNDED,
            border_style=PALETTE["border"],
            title="OUTPUT",
            title_align="left",
        ))

    # ------------------------------------------------------------------
    # Footer
    # ------------------------------------------------------------------

    def print_footer(self, status: str = "COMPLETED") -> None:
        c = _status_color(status)
        self.rich.print(Panel(
            Text.from_markup(f"[bold {c}]■[/bold {c}]  [bold white]{status}[/bold white]"),
            box=ROUNDED,
            border_style=PALETTE["border"],
            padding=(0, 2),
        ))

    # ------------------------------------------------------------------
    # Error
    # ------------------------------------------------------------------

    def print_error(self, message: str) -> None:
        self.rich.print()
        self.rich.print(Panel(
            f"[bold {PALETTE['red']}]ERROR[/bold {PALETTE['red']}]: {message}",
            border_style=PALETTE["red"],
            box=ROUNDED,
            padding=(1, 2),
        ))
        self.rich.print()

    # ------------------------------------------------------------------
    # Line
    # ------------------------------------------------------------------

    def rule(self, title: str = "") -> None:
        from rich.rule import Rule
        self.rich.print(Rule(title, style=PALETTE["border"]))

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _metric_card(self, label: str, value: float, unit: str, accent: str) -> RenderableType:
        """Render one metric card as a rich Panel."""
        if abs(value) >= 1000:
            val_str = f"{value:.0f}"
        elif abs(value) >= 10:
            val_str = f"{value:.1f}"
        elif abs(value) >= 1:
            val_str = f"{value:.2f}"
        else:
            val_str = f"{value:.3f}"

        content = Text()
        content.append(val_str, style=f"bold {accent}")
        content.append("  ", style="")
        content.append(unit, style=PALETTE["muted"])

        return Panel(
            content,
            box=ROUNDED,
            border_style=PALETTE["border"],
            title=label,
            title_align="left",
            padding=(0, 2),
        )

    def _gauge_card(self, stability: float) -> RenderableType:
        """Render the stability gauge as a rich Panel."""
        if stability >= 0.80:
            c = PALETTE["green"]
            bar_color = "green"
        elif stability >= 0.50:
            c = PALETTE["yellow"]
            bar_color = "yellow"
        else:
            c = PALETTE["red"]
            bar_color = "red"

        fill = int(stability * 20)
        bar = Text()
        bar.append("█" * fill, style=bar_color)
        bar.append("░" * (20 - fill), style=PALETTE["muted"])

        content = Text()
        content.append(f"{stability:.3f}  ", style=f"bold {c}")
        content.append(bar)

        return Panel(
            content,
            box=ROUNDED,
            border_style=PALETTE["border"],
            title="STABILITY",
            title_align="left",
            padding=(0, 2),
        )

    def _stat_card(self, label: str, value: str, accent: str) -> RenderableType:
        """Render a stat card (label in title, value in body)."""
        return Panel(
            Text(value, style=f"bold {accent}"),
            box=ROUNDED,
            border_style=PALETTE["border"],
            title=label,
            title_align="left",
            padding=(0, 2),
        )


# ======================================================================
# Convenience
# ======================================================================

_global_console: IndustrialConsole | None = None


def get_console() -> IndustrialConsole:
    global _global_console
    if _global_console is None:
        _global_console = IndustrialConsole()
    return _global_console
