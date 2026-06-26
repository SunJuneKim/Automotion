from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Callable

import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from automotion.core.config import AppConfig, CaptureConfig
from automotion.core.frame_buffer import FrameBuffer
from automotion.input.controller import InputController
from automotion.strategies.base import ActionResult, BaseStrategy
from automotion.strategies.example import ExampleStrategy
from automotion.vision.models import MatchResult
from automotion.vision.recognizer import Recognizer

if TYPE_CHECKING:
    from automotion.capture.screen_capturer import ScreenCapturer

logger = logging.getLogger(__name__)

STRATEGY_REGISTRY: dict[str, type[BaseStrategy]] = {
    "example": ExampleStrategy,
}


class CaptureWorker(QThread):
    """Background thread that continuously captures frames."""

    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        capturer: ScreenCapturer,
        frame_buffer: FrameBuffer,
        capture_config: CaptureConfig,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._capturer = capturer
        self._frame_buffer = frame_buffer
        self._capture_config = capture_config
        self._running = False

    def run(self) -> None:
        self._running = True
        interval = 1.0 / max(self._capture_config.fps, 1)

        while self._running:
            started = time.perf_counter()
            try:
                frame = self._capturer.capture(self._capture_config)
                if frame is not None:
                    self._frame_buffer.update(frame)
            except Exception as exc:
                logger.exception("Capture failed")
                self.error_occurred.emit(str(exc))

            elapsed = time.perf_counter() - started
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def stop(self) -> None:
        self._running = False
        self.wait(3000)


class Engine(QThread):
    """
    Main processing loop: read latest frame → recognize → strategy/action → emit preview.
    """

    frame_ready = pyqtSignal(object, object, float)  # QImage/np.ndarray, results, fps
    log_message = pyqtSignal(str)
    action_performed = pyqtSignal(object)  # ActionResult

    def __init__(
        self,
        config: AppConfig,
        frame_buffer: FrameBuffer,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._frame_buffer = frame_buffer
        self._running = False
        self._paused = False

        self._recognizer = Recognizer(config.vision)
        self._input = InputController(config.input)
        self._strategy = self._create_strategy(config.engine.strategy)

        self._frame_count = 0
        self._fps_timer = time.perf_counter()
        self._current_fps = 0.0
        self._last_action_time = 0.0

    def _create_strategy(self, name: str) -> BaseStrategy | None:
        strategy_cls = STRATEGY_REGISTRY.get(name)
        if strategy_cls is None:
            self.log_message.emit(f"Unknown strategy '{name}', running preview-only mode.")
            return None
        return strategy_cls()

    def set_strategy(self, name: str) -> None:
        if self._strategy:
            self._strategy.on_stop()
        self._strategy = self._create_strategy(name)
        if self._strategy:
            self._strategy.on_start()
            self.log_message.emit(f"Strategy switched to: {self._strategy.name}")

    def set_match_callback(self, callback: Callable[[np.ndarray], list[MatchResult]]) -> None:
        """Optional hook for custom recognition without a strategy."""
        self._match_callback = callback

    def run(self) -> None:
        self._running = True
        if self._strategy:
            self._strategy.on_start()

        interval = 1.0 / max(self._config.engine.preview_fps, 1)

        while self._running:
            if self._paused:
                time.sleep(0.05)
                continue

            started = time.perf_counter()
            frame = self._frame_buffer.latest()
            if frame is None:
                time.sleep(0.01)
                continue

            preview = frame.copy()
            results: list[MatchResult] = []
            action: ActionResult | None = None

            try:
                if self._strategy:
                    action = self._strategy.on_frame(frame, self._recognizer, self._input)
                    if action and action.matches:
                        results = action.matches

                preview = self._recognizer.draw_results(preview, results)

                if action and action.performed and self._can_perform_action():
                    self._last_action_time = time.perf_counter()
                    self.action_performed.emit(action)
                    if action.message:
                        self.log_message.emit(action.message)

            except Exception as exc:
                logger.exception("Engine loop error")
                self.log_message.emit(f"Engine error: {exc}")

            self._update_fps()
            self.frame_ready.emit(preview, results, self._current_fps)

            elapsed = time.perf_counter() - started
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        if self._strategy:
            self._strategy.on_stop()

    def _can_perform_action(self) -> bool:
        cooldown = self._config.engine.action_cooldown_ms / 1000.0
        return (time.perf_counter() - self._last_action_time) >= cooldown

    def _update_fps(self) -> None:
        self._frame_count += 1
        now = time.perf_counter()
        if now - self._fps_timer >= 1.0:
            self._current_fps = self._frame_count / (now - self._fps_timer)
            self._frame_count = 0
            self._fps_timer = now

    def pause(self) -> None:
        self._paused = True
        self.log_message.emit("Engine paused.")

    def resume(self) -> None:
        self._paused = False
        self.log_message.emit("Engine resumed.")

    def stop(self) -> None:
        self._running = False
        self.wait(3000)

    @property
    def recognizer(self) -> Recognizer:
        return self._recognizer

    @property
    def input_controller(self) -> InputController:
        return self._input
