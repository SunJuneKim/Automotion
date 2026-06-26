from __future__ import annotations

import logging

from automotion.strategies.base import ActionResult, BaseStrategy

logger = logging.getLogger(__name__)


class ExampleStrategy(BaseStrategy):
    """
    Demo strategy: find the first loaded template and click its center.
    Replace or extend this for real automation scenarios.
    """

    name = "example"

    def __init__(self) -> None:
        self._template_name: str | None = None

    def on_start(self) -> None:
        logger.info("ExampleStrategy started.")

    def on_frame(self, frame, recognizer, input_ctrl) -> ActionResult:
        template_names = recognizer.get_template_names()
        if not template_names:
            return ActionResult(message="No templates loaded. Add PNG files to assets/templates/.")

        if self._template_name is None:
            self._template_name = template_names[0]

        match = recognizer.match_by_name(frame, self._template_name)
        if match is None:
            return ActionResult()

        center = match.center
        input_ctrl.click(center.x, center.y)
        return ActionResult(
            matches=[match],
            performed=True,
            message=f"Clicked '{self._template_name}' at ({center.x}, {center.y}) conf={match.confidence:.2f}",
        )
