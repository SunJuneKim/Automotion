from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, pyqtSignal

from automotion.capture.screen_capturer import ScreenCapturer
from automotion.core.config import AppConfig
from automotion.core.engine import CaptureWorker, Engine
from automotion.core.frame_buffer import FrameBuffer

logger = logging.getLogger(__name__)


class AppController(QObject):
    """Mediates between UI and capture/engine workers."""

    frame_ready = pyqtSignal(object, object, float)
    log_message = pyqtSignal(str)
    state_changed = pyqtSignal(str)  # idle | running | paused

    def __init__(self, config: AppConfig | None = None, parent=None) -> None:
        super().__init__(parent)
        self._config = config or AppConfig.load()
        self._frame_buffer = FrameBuffer()
        self._capturer = ScreenCapturer()
        self._capture_worker: CaptureWorker | None = None
        self._engine: Engine | None = None
        self._state = "idle"

    @property
    def config(self) -> AppConfig:
        return self._config

    @property
    def capturer(self) -> ScreenCapturer:
        return self._capturer

    @property
    def state(self) -> str:
        return self._state

    def reload_config(self, path: str = "config.yaml") -> None:
        self._config = AppConfig.load(path)
        self.log_message.emit("Configuration reloaded.")

    def start(self) -> None:
        if self._state == "running":
            return

        self._frame_buffer.clear()
        self._capture_worker = CaptureWorker(
            self._capturer,
            self._frame_buffer,
            self._config.capture,
        )
        self._engine = Engine(self._config, self._frame_buffer)

        self._capture_worker.error_occurred.connect(self._on_error)
        self._engine.frame_ready.connect(self.frame_ready.emit)
        self._engine.log_message.connect(self.log_message.emit)
        self._engine.log_message.connect(self._forward_log)

        self._capture_worker.start()
        self._engine.start()

        self._set_state("running")
        self.log_message.emit("Automation started.")

    def pause(self) -> None:
        if self._engine and self._state == "running":
            self._engine.pause()
            self._set_state("paused")

    def resume(self) -> None:
        if self._engine and self._state == "paused":
            self._engine.resume()
            self._set_state("running")

    def stop(self) -> None:
        if self._capture_worker:
            self._capture_worker.stop()
            self._capture_worker = None

        if self._engine:
            self._engine.stop()
            self._engine = None

        self._frame_buffer.clear()
        self._set_state("idle")
        self.log_message.emit("Automation stopped.")

    def set_strategy(self, name: str) -> None:
        self._config.engine.strategy = name
        if self._engine:
            self._engine.set_strategy(name)

    def _set_state(self, state: str) -> None:
        self._state = state
        self.state_changed.emit(state)

    def _on_error(self, message: str) -> None:
        logger.error("Capture error: %s", message)
        self.log_message.emit(f"Capture error: {message}")

    def _forward_log(self, message: str) -> None:
        logger.info(message)
