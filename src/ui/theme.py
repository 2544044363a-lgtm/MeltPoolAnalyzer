"""Design tokens and stylesheet factory for the MeltPoolAnalyzer dashboard.

All visual constants are defined here so the entire UI can be re-themed
by changing values in one place.
"""

from __future__ import annotations

# ======================================================================
# Color Tokens
# ======================================================================

# Backgrounds
COLOR_BG = "#0B0F14"
COLOR_SURFACE = "#121826"
COLOR_SURFACE_CARD = "#151C25"
COLOR_SURFACE_BUTTON = "#1A2332"

# Borders
COLOR_BORDER = "#2A3A4A"
COLOR_BORDER_VIDEO = "#263445"
COLOR_BORDER_CARD = "#1E2D3D"

# Accent / brand
COLOR_ACCENT_GREEN = "#00FF88"
COLOR_START_GREEN = "#00C853"
COLOR_STOP_RED = "#FF1744"
COLOR_RESET_GRAY = "#607D8B"
COLOR_BLUE = "#2979FF"

# Mask overlay
COLOR_MASK_RED = "#FF0000"
MASK_ALPHA = 0.35

# Text
COLOR_TEXT_PRIMARY = "#E0E0E0"
COLOR_TEXT_SECONDARY = "#8A9BA8"
COLOR_TEXT_DIM = "#546E7A"

# Gauge
COLOR_GAUGE_GREEN = "#00FF88"
COLOR_GAUGE_YELLOW = "#FFD600"
COLOR_GAUGE_RED = "#FF1744"

# Chart curves
COLOR_CHART_AREA = "#00FF88"
COLOR_CHART_WIDTH = "#2979FF"
COLOR_CHART_STABILITY = "#FFD600"

# Grid
COLOR_GRID = "#1F2A3A"

# Status dot
COLOR_STATUS_RUNNING = "#00FF88"
COLOR_STATUS_IDLE = "#607D8B"
COLOR_STATUS_WARNING = "#FFD600"
COLOR_STATUS_ERROR = "#FF1744"

# ======================================================================
# Typography
# ======================================================================

FONT_MONOSPACE = "Consolas, 'Courier New', 'Microsoft YaHei', monospace"
FONT_SYSTEM = "Segoe UI, 'Microsoft YaHei', 'PingFang SC', sans-serif"
FONT_DIGITAL = "Consolas, 'Courier New', monospace"

FONT_SIZE_XS = 10
FONT_SIZE_SM = 12
FONT_SIZE_BODY = 14
FONT_SIZE_LG = 18
FONT_SIZE_XL = 24
FONT_SIZE_XXL = 32
FONT_SIZE_HERO = 48

# ======================================================================
# Layout Constants
# ======================================================================

WINDOW_WIDTH = 1920
WINDOW_HEIGHT = 1080

TOP_BAR_HEIGHT = 60
CONTROL_BAR_HEIGHT = 60
CHART_HEIGHT = 120

VIDEO_WIDTH = 1280
VIDEO_HEIGHT = 840
VIDEO_PADDING = 10

METRICS_WIDTH = 640
METRICS_HEIGHT = 840

CARD_HEIGHT = 180
CARD_GAP = 15
CARD_PADDING_H = 12
CARD_PADDING_V = 12

BUTTON_WIDTH = 120
BUTTON_HEIGHT = 36

CHART_BUFFER_SIZE = 100

# ======================================================================
# Stylesheet Factory
# ======================================================================


def get_app_stylesheet() -> str:
    """Return the global application stylesheet."""
    return f"""
    /* ---- Global ------------------------------------------------ */
    QMainWindow {{
        background-color: {COLOR_BG};
    }}

    QWidget {{
        color: {COLOR_TEXT_PRIMARY};
        font-family: {FONT_SYSTEM};
        font-size: {FONT_SIZE_BODY}px;
    }}

    /* ---- Menu Bar ---------------------------------------------- */
    QMenuBar {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        border-bottom: 1px solid {COLOR_BORDER};
        padding: 2px 8px;
        font-size: {FONT_SIZE_BODY}px;
    }}

    QMenuBar::item:selected {{
        background-color: {COLOR_SURFACE_CARD};
    }}

    QMenu {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        padding: 4px 0;
    }}

    QMenu::item:selected {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_ACCENT_GREEN};
    }}

    QMenu::separator {{
        height: 1px;
        background: {COLOR_BORDER};
        margin: 4px 8px;
    }}

    /* ---- Labels ------------------------------------------------ */
    QLabel {{
        color: {COLOR_TEXT_PRIMARY};
        background: transparent;
    }}

    /* ---- Push Buttons ------------------------------------------ */
    QPushButton {{
        background-color: {COLOR_SURFACE_BUTTON};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 4px;
        padding: 6px 16px;
        font-size: {FONT_SIZE_BODY}px;
        min-height: 24px;
    }}

    QPushButton:hover {{
        background-color: #1E2D3D;
        border-color: {COLOR_ACCENT_GREEN};
    }}

    QPushButton:pressed {{
        background-color: #0F1A24;
    }}

    QPushButton:disabled {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_DIM};
        border-color: {COLOR_BORDER};
    }}

    /* ---- SpinBox ----------------------------------------------- */
    QSpinBox, QDoubleSpinBox {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 4px 8px;
    }}

    QSpinBox:focus, QDoubleSpinBox:focus {{
        border-color: {COLOR_ACCENT_GREEN};
    }}

    /* ---- Combobox ---------------------------------------------- */
    QComboBox {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 4px 8px;
    }}

    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        selection-background-color: {COLOR_SURFACE_CARD};
        selection-color: {COLOR_ACCENT_GREEN};
        border: 1px solid {COLOR_BORDER};
    }}

    /* ---- LineEdit ---------------------------------------------- */
    QLineEdit {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 4px 8px;
    }}

    QLineEdit:focus {{
        border-color: {COLOR_ACCENT_GREEN};
    }}

    /* ---- GroupBox ---------------------------------------------- */
    QGroupBox {{
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 4px;
        margin-top: 12px;
        padding-top: 16px;
        font-weight: bold;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {COLOR_ACCENT_GREEN};
    }}

    /* ---- Tab Widget -------------------------------------------- */
    QTabWidget::pane {{
        border: 1px solid {COLOR_BORDER};
        background-color: {COLOR_BG};
    }}

    QTabBar::tab {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_SECONDARY};
        border: 1px solid {COLOR_BORDER};
        padding: 6px 20px;
        border-top-left-radius: 4px;
        border-top-right-radius: 4px;
    }}

    QTabBar::tab:selected {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_ACCENT_GREEN};
        border-bottom-color: {COLOR_SURFACE_CARD};
    }}

    QTabBar::tab:hover {{
        color: {COLOR_TEXT_PRIMARY};
    }}

    /* ---- Scrollbar --------------------------------------------- */
    QScrollBar:vertical {{
        background: {COLOR_BG};
        width: 8px;
        margin: 0;
    }}

    QScrollBar::handle:vertical {{
        background: {COLOR_BORDER};
        border-radius: 4px;
        min-height: 30px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {COLOR_TEXT_DIM};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: {COLOR_BG};
        height: 8px;
        margin: 0;
    }}

    QScrollBar::handle:horizontal {{
        background: {COLOR_BORDER};
        border-radius: 4px;
        min-width: 30px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background: {COLOR_TEXT_DIM};
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* ---- Table ------------------------------------------------- */
    QTableWidget {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        gridline-color: {COLOR_BORDER};
        alternate-background-color: {COLOR_SURFACE_CARD};
    }}

    QHeaderView::section {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_ACCENT_GREEN};
        border: 1px solid {COLOR_BORDER};
        padding: 4px 8px;
    }}

    QTableWidget::item:selected {{
        background-color: #1A3A4A;
        color: {COLOR_ACCENT_GREEN};
    }}

    /* ---- TextEdit / LogView ------------------------------------ */
    QTextEdit, QPlainTextEdit {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        font-family: {FONT_MONOSPACE};
    }}

    /* ---- CheckBox ---------------------------------------------- */
    QCheckBox {{
        color: {COLOR_TEXT_PRIMARY};
        spacing: 6px;
    }}

    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {COLOR_BORDER};
        border-radius: 2px;
        background: {COLOR_SURFACE_CARD};
    }}

    QCheckBox::indicator:checked {{
        background: {COLOR_ACCENT_GREEN};
        border-color: {COLOR_ACCENT_GREEN};
    }}

    /* ---- DateEdit ---------------------------------------------- */
    QDateEdit {{
        background-color: {COLOR_SURFACE_CARD};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        border-radius: 3px;
        padding: 4px 8px;
    }}

    /* ---- Dialog ------------------------------------------------ */
    QDialog {{
        background-color: {COLOR_BG};
    }}

    /* ---- ToolTips ---------------------------------------------- */
    QToolTip {{
        background-color: {COLOR_SURFACE};
        color: {COLOR_TEXT_PRIMARY};
        border: 1px solid {COLOR_BORDER};
        padding: 4px 8px;
    }}
    """
