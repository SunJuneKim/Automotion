from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any

from automotion.core.config import InputConfig

logger = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"


class MouseButton(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    MIDDLE = "middle"


@dataclass
class InputAction:
    kind: str
    params: dict[str, Any]


class InputController:
    """Mouse and keyboard control with pydirectinput (Windows) fallback."""

    def __init__(self, config: InputConfig) -> None:
        self._config = config
        self._enabled = True
        self._backend = self._init_backend(config.backend)

    def _init_backend(self, name: str):
        if not IS_WINDOWS:
            logger.warning("Input control is limited outside Windows.")
            return None

        if name == "pydirectinput":
            try:
                import pydirectinput

                pydirectinput.PAUSE = self._config.click_delay_ms / 1000.0
                if self._config.failsafe:
                    pydirectinput.FAILSAFE = True
                return pydirectinput
            except ImportError:
                logger.warning("pydirectinput not available, trying pyautogui.")

        try:
            import pyautogui

            pyautogui.PAUSE = self._config.click_delay_ms / 1000.0
            if self._config.failsafe:
                pyautogui.FAILSAFE = True
            return pyautogui
        except ImportError:
            logger.warning("No input backend available.")
            return None

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value

    def move_to(self, x: int, y: int, duration: float = 0.0) -> None:
        if not self._enabled or self._backend is None:
            return
        self._backend.moveTo(x, y, duration=duration)

    def click(
        self,
        x: int | None = None,
        y: int | None = None,
        button: MouseButton = MouseButton.LEFT,
        clicks: int = 1,
    ) -> None:
        if not self._enabled or self._backend is None:
            return

        if x is not None and y is not None:
            self.move_to(x, y)

        self._backend.click(x=x, y=y, button=button.value, clicks=clicks)
        time.sleep(self._config.click_delay_ms / 1000.0)

    def drag(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.3,
        button: MouseButton = MouseButton.LEFT,
    ) -> None:
        if not self._enabled or self._backend is None:
            return

        if hasattr(self._backend, "drag"):
            self._backend.drag(start_x, start_y, end_x, end_y, duration=duration, button=button.value)
        else:
            self.move_to(start_x, start_y)
            self._backend.mouseDown(button=button.value)
            self._backend.moveTo(end_x, end_y, duration=duration)
            self._backend.mouseUp(button=button.value)

    def press_key(self, key: str) -> None:
        if not self._enabled or self._backend is None:
            return
        self._backend.press(key)

    def type_text(self, text: str, interval: float = 0.05) -> None:
        if not self._enabled or self._backend is None:
            return

        if hasattr(self._backend, "typewrite"):
            self._backend.typewrite(text, interval=interval)
        elif hasattr(self._backend, "write"):
            self._backend.write(text, interval=interval)

    def hotkey(self, *keys: str) -> None:
        if not self._enabled or self._backend is None:
            return
        self._backend.hotkey(*keys)

    def delay(self, seconds: float) -> None:
        time.sleep(seconds)

    def run_sequence(self, actions: list[InputAction]) -> None:
        for action in actions:
            self._execute_action(action)

    def _execute_action(self, action: InputAction) -> None:
        kind = action.kind
        params = action.params

        if kind == "move":
            self.move_to(params["x"], params["y"], params.get("duration", 0.0))
        elif kind == "click":
            self.click(
                params.get("x"),
                params.get("y"),
                MouseButton(params.get("button", "left")),
                params.get("clicks", 1),
            )
        elif kind == "key":
            self.press_key(params["key"])
        elif kind == "text":
            self.type_text(params["text"], params.get("interval", 0.05))
        elif kind == "hotkey":
            self.hotkey(*params["keys"])
        elif kind == "delay":
            self.delay(params["seconds"])
        else:
            logger.warning("Unknown input action: %s", kind)
