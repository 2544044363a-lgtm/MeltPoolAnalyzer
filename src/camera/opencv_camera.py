"""OpenCV camera fallback adapter."""

from __future__ import annotations

from src.camera.video_source import VideoSource


class OpenCVCamera(VideoSource):
    """Fallback adapter for USB cameras or DirectShow-compatible devices."""

