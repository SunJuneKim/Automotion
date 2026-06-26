from __future__ import annotations

import cv2
import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget


class PreviewWidget(QWidget):
    """Displays live capture frames with optional match overlays."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._label = QLabel("Preview")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setMinimumSize(640, 360)
        self._label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._label.setStyleSheet("background-color: #1e1e1e; color: #888; border: 1px solid #333;")

        self._fps_label = QLabel("FPS: --")
        self._fps_label.setStyleSheet("color: #aaa;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label, stretch=1)
        layout.addWidget(self._fps_label)

    def update_frame(self, frame: np.ndarray, fps: float = 0.0) -> None:
        if frame is None or frame.size == 0:
            return

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        image = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(image.copy())

        scaled = pixmap.scaled(
            self._label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._label.setPixmap(scaled)
        self._fps_label.setText(f"FPS: {fps:.1f}")

    def clear(self) -> None:
        self._label.clear()
        self._label.setText("Preview")
        self._fps_label.setText("FPS: --")
