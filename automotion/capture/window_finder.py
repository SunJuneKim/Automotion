from __future__ import annotations

import logging
import sys

from automotion.capture.screen_capturer import WindowInfo

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"


class WindowFinder:
    """Finds top-level Windows and resolves HWND by title."""

    def list_windows(self) -> list[WindowInfo]:
        if not IS_WINDOWS:
            return []

        import win32gui

        windows: list[WindowInfo] = []

        def callback(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd)
            if not title.strip():
                return True
            class_name = win32gui.GetClassName(hwnd)
            windows.append(WindowInfo(hwnd=hwnd, title=title, class_name=class_name))
            return True

        win32gui.EnumWindows(callback, None)
        return sorted(windows, key=lambda w: w.title.lower())

    def find_by_title(self, partial_title: str) -> int | None:
        if not partial_title:
            return None

        partial = partial_title.lower()
        for window in self.list_windows():
            if partial in window.title.lower():
                return window.hwnd
        return None

    def get_window_rect(self, hwnd: int) -> tuple[int, int, int, int] | None:
        if not IS_WINDOWS:
            return None

        import win32gui

        if not win32gui.IsWindow(hwnd):
            return None

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        return left, top, right - left, bottom - top
