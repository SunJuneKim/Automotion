from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import numpy as np

from automotion.core.config import CaptureConfig, CaptureMode

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    class_name: str


class ScreenCapturer:
    """Captures screen regions using mss (Windows/Linux/macOS for full/region)."""

    def __init__(self) -> None:
        self._mss = None
        self._target_hwnd: int | None = None

        if IS_WINDOWS:
            try:
                import mss

                self._mss = mss.mss()
            except ImportError:
                logger.warning("mss not installed; capture will return placeholder frames.")

    def set_target_window(self, hwnd: int | None) -> None:
        self._target_hwnd = hwnd

    def capture(self, config: CaptureConfig) -> np.ndarray | None:
        if self._mss is None:
            return self._placeholder_frame(config.region[2], config.region[3])

        try:
            if config.mode == CaptureMode.FULL:
                monitor = self._mss.monitors[1]
                shot = self._mss.grab(monitor)
            elif config.mode == CaptureMode.WINDOW and IS_WINDOWS and self._target_hwnd:
                shot = self._capture_window(self._target_hwnd)
                if shot is None:
                    return None
            else:
                x, y, w, h = config.region
                shot = self._mss.grab({"left": x, "top": y, "width": w, "height": h})

            frame = np.array(shot, dtype=np.uint8)
            return frame[:, :, :3]  # BGRA → BGR
        except Exception:
            logger.exception("Failed to capture screen")
            return None

    def _capture_window(self, hwnd: int):
        if not IS_WINDOWS:
            return None

        import win32gui

        if not win32gui.IsWindow(hwnd):
            return None

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = max(right - left, 1)
        height = max(bottom - top, 1)
        return self._mss.grab({"left": left, "top": top, "width": width, "height": height})

    @staticmethod
    def _placeholder_frame(width: int, height: int) -> np.ndarray:
        """Fallback frame for non-Windows dev environments."""
        import cv2

        w, h = max(width, 320), max(height, 240)
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        cv2.putText(
            frame,
            "Preview placeholder (run on Windows for live capture)",
            (20, h // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 200, 255),
            1,
            cv2.LINE_AA,
        )
        return frame
