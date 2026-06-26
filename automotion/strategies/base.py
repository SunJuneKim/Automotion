from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

from automotion.input.controller import InputController
from automotion.vision.models import MatchResult
from automotion.vision.recognizer import Recognizer


@dataclass
class ActionResult:
    """Outcome of a strategy step."""

    matches: list[MatchResult] = field(default_factory=list)
    performed: bool = False
    message: str = ""


class BaseStrategy(ABC):
    """Base class for automation scenarios."""

    name: str = "base"

    def on_start(self) -> None:
        """Called when the engine starts."""

    def on_stop(self) -> None:
        """Called when the engine stops."""

    @abstractmethod
    def on_frame(
        self,
        frame: np.ndarray,
        recognizer: Recognizer,
        input_ctrl: InputController,
    ) -> ActionResult:
        """Process one frame and optionally perform input actions."""
