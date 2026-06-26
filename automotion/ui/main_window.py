from __future__ import annotations

import logging
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from automotion.capture.window_finder import WindowFinder
from automotion.core.config import AppConfig, CaptureMode
from automotion.core.controller import AppController
from automotion.ui.preview_widget import PreviewWidget

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Main application window with live preview and control panel."""

    def __init__(self, controller: AppController | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Automotion")
        self.resize(1100, 720)

        self._controller = controller or AppController()
        self._window_finder = WindowFinder()

        self._preview = PreviewWidget()
        self._control_panel = self._build_control_panel()
        self._log_panel = self._build_log_panel()

        central = QWidget()
        root = QHBoxLayout(central)

        left = QVBoxLayout()
        left.addWidget(self._preview, stretch=1)
        left.addWidget(self._log_panel)

        root.addLayout(left, stretch=3)
        root.addWidget(self._control_panel, stretch=1)
        self.setCentralWidget(central)

        self._controller.frame_ready.connect(self._on_frame_ready)
        self._controller.log_message.connect(self._append_log)
        self._controller.state_changed.connect(self._on_state_changed)

        self._load_ui_from_config()
        self._refresh_windows()

    def _build_control_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)

        capture_group = QGroupBox("캡처 설정")
        capture_form = QFormLayout(capture_group)

        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["region", "window", "full"])
        capture_form.addRow("모드", self._mode_combo)

        self._window_combo = QComboBox()
        self._window_combo.setEditable(True)
        refresh_btn = QPushButton("창 목록 새로고침")
        refresh_btn.clicked.connect(self._refresh_windows)
        window_row = QHBoxLayout()
        window_row.addWidget(self._window_combo, stretch=1)
        window_row.addWidget(refresh_btn)
        capture_form.addRow("대상 창", window_row)

        self._region_x = QSpinBox()
        self._region_y = QSpinBox()
        self._region_w = QSpinBox()
        self._region_h = QSpinBox()
        for spin, max_val in (
            (self._region_x, 9999),
            (self._region_y, 9999),
            (self._region_w, 9999),
            (self._region_h, 9999),
        ):
            spin.setRange(0, max_val)
        region_row = QHBoxLayout()
        region_row.addWidget(QLabel("X"))
        region_row.addWidget(self._region_x)
        region_row.addWidget(QLabel("Y"))
        region_row.addWidget(self._region_y)
        region_row.addWidget(QLabel("W"))
        region_row.addWidget(self._region_w)
        region_row.addWidget(QLabel("H"))
        region_row.addWidget(self._region_h)
        capture_form.addRow("ROI", region_row)

        self._capture_fps = QSpinBox()
        self._capture_fps.setRange(1, 120)
        capture_form.addRow("캡처 FPS", self._capture_fps)

        vision_group = QGroupBox("인식 설정")
        vision_form = QFormLayout(vision_group)

        self._threshold = QLineEdit("0.85")
        vision_form.addRow("매칭 임계값", self._threshold)

        self._strategy_combo = QComboBox()
        self._strategy_combo.addItems(["example"])
        vision_form.addRow("전략", self._strategy_combo)

        control_group = QGroupBox("제어")
        control_layout = QVBoxLayout(control_group)

        btn_row = QHBoxLayout()
        self._start_btn = QPushButton("▶ 시작")
        self._pause_btn = QPushButton("⏸ 일시정지")
        self._stop_btn = QPushButton("⏹ 중지")
        self._start_btn.clicked.connect(self._on_start)
        self._pause_btn.clicked.connect(self._on_pause)
        self._stop_btn.clicked.connect(self._on_stop)
        btn_row.addWidget(self._start_btn)
        btn_row.addWidget(self._pause_btn)
        btn_row.addWidget(self._stop_btn)
        control_layout.addLayout(btn_row)

        self._status_label = QLabel("상태: idle")
        control_layout.addWidget(self._status_label)

        layout.addWidget(capture_group)
        layout.addWidget(vision_group)
        layout.addWidget(control_group)
        layout.addStretch()
        return panel

    def _build_log_panel(self) -> QWidget:
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(140)
        self._log_text.setPlaceholderText("로그...")
        return self._log_text

    def _load_ui_from_config(self) -> None:
        cfg = self._controller.config
        self._mode_combo.setCurrentText(cfg.capture.mode.value)
        self._window_combo.setEditText(cfg.capture.window_title)
        x, y, w, h = cfg.capture.region
        self._region_x.setValue(x)
        self._region_y.setValue(y)
        self._region_w.setValue(w)
        self._region_h.setValue(h)
        self._capture_fps.setValue(cfg.capture.fps)
        self._threshold.setText(str(cfg.vision.default_threshold))
        self._strategy_combo.setCurrentText(cfg.engine.strategy)

    def _apply_ui_to_config(self) -> None:
        cfg = self._controller.config
        cfg.capture.mode = CaptureMode(self._mode_combo.currentText())
        cfg.capture.window_title = self._window_combo.currentText()
        cfg.capture.region = (
            self._region_x.value(),
            self._region_y.value(),
            self._region_w.value(),
            self._region_h.value(),
        )
        cfg.capture.fps = self._capture_fps.value()
        try:
            cfg.vision.default_threshold = float(self._threshold.text())
        except ValueError:
            cfg.vision.default_threshold = 0.85
        cfg.engine.strategy = self._strategy_combo.currentText()

        if cfg.capture.mode == CaptureMode.WINDOW:
            hwnd = self._window_finder.find_by_title(cfg.capture.window_title)
            self._controller.capturer.set_target_window(hwnd)

    def _refresh_windows(self) -> None:
        current = self._window_combo.currentText()
        self._window_combo.clear()
        windows = self._window_finder.list_windows()
        for window in windows:
            self._window_combo.addItem(window.title, userData=window.hwnd)
        if current:
            self._window_combo.setEditText(current)
        self._append_log(f"Found {len(windows)} windows.")

    def _on_start(self) -> None:
        self._apply_ui_to_config()
        self._controller.set_strategy(self._strategy_combo.currentText())
        self._controller.start()

    def _on_pause(self) -> None:
        state = self._controller.state
        if state == "paused":
            self._controller.resume()
        elif state == "running":
            self._controller.pause()

    def _on_stop(self) -> None:
        self._controller.stop()
        self._preview.clear()

    def _on_frame_ready(self, frame, results, fps) -> None:
        self._preview.update_frame(frame, fps)
        if results:
            for match in results:
                self._append_log(
                    f"Match: {match.label} ({match.x},{match.y}) conf={match.confidence:.2f}"
                )

    def _on_state_changed(self, state: str) -> None:
        self._status_label.setText(f"상태: {state}")
        running = state == "running"
        paused = state == "paused"
        self._start_btn.setEnabled(not running and not paused)
        self._pause_btn.setEnabled(running or paused)
        self._pause_btn.setText("▶ 재개" if paused else "⏸ 일시정지")
        self._stop_btn.setEnabled(running or paused)

    def _append_log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")

    def closeEvent(self, event) -> None:
        self._controller.stop()
        super().closeEvent(event)
