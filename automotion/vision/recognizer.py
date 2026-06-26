from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

from automotion.core.config import VisionConfig
from automotion.vision.models import MatchResult, Point

logger = logging.getLogger(__name__)


class Recognizer:
    """Template matching and simple color detection on BGR frames."""

    def __init__(self, config: VisionConfig) -> None:
        self._config = config
        self._templates: dict[str, np.ndarray] = {}
        self._load_templates()

    def _load_templates(self) -> None:
        templates_dir = self._config.templates_dir
        if not templates_dir.exists():
            templates_dir.mkdir(parents=True, exist_ok=True)
            logger.info("Created templates directory: %s", templates_dir)
            return

        for path in templates_dir.glob("*.png"):
            image = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if image is not None:
                self._templates[path.stem] = image
                logger.debug("Loaded template: %s", path.name)

    def reload_templates(self) -> None:
        self._templates.clear()
        self._load_templates()

    def get_template_names(self) -> list[str]:
        return sorted(self._templates.keys())

    def get_template(self, name: str) -> np.ndarray | None:
        return self._templates.get(name)

    def match_template(
        self,
        frame: np.ndarray,
        template: np.ndarray,
        threshold: float | None = None,
        label: str = "",
    ) -> MatchResult | None:
        threshold = threshold if threshold is not None else self._config.default_threshold

        if frame.size == 0 or template.size == 0:
            return None

        frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        result = cv2.matchTemplate(frame_gray, template_gray, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val < threshold:
            return None

        h, w = template_gray.shape[:2]
        return MatchResult(
            x=max_loc[0],
            y=max_loc[1],
            width=w,
            height=h,
            confidence=float(max_val),
            label=label,
        )

    def match_all(
        self,
        frame: np.ndarray,
        template: np.ndarray,
        threshold: float | None = None,
        label: str = "",
    ) -> list[MatchResult]:
        threshold = threshold if threshold is not None else self._config.default_threshold

        if frame.size == 0 or template.size == 0:
            return []

        frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        h, w = template_gray.shape[:2]

        result = cv2.matchTemplate(frame_gray, template_gray, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)

        matches: list[MatchResult] = []
        for pt_y, pt_x in zip(*locations):
            confidence = float(result[pt_y, pt_x])
            matches.append(
                MatchResult(
                    x=int(pt_x),
                    y=int(pt_y),
                    width=w,
                    height=h,
                    confidence=confidence,
                    label=label,
                )
            )

        return self._non_max_suppression(matches)

    def match_by_name(
        self,
        frame: np.ndarray,
        template_name: str,
        threshold: float | None = None,
    ) -> MatchResult | None:
        template = self._templates.get(template_name)
        if template is None:
            return None
        return self.match_template(frame, template, threshold, label=template_name)

    def find_color(
        self,
        frame: np.ndarray,
        lower_hsv: tuple[int, int, int],
        upper_hsv: tuple[int, int, int],
    ) -> list[Point]:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array(lower_hsv), np.array(upper_hsv))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        points: list[Point] = []
        for contour in contours:
            moments = cv2.moments(contour)
            if moments["m00"] == 0:
                continue
            cx = int(moments["m10"] / moments["m00"])
            cy = int(moments["m01"] / moments["m00"])
            points.append(Point(cx, cy))
        return points

    def draw_results(self, frame: np.ndarray, results: list[MatchResult]) -> np.ndarray:
        annotated = frame.copy()
        for match in results:
            color = (0, 255, 0)
            cv2.rectangle(
                annotated,
                (match.x, match.y),
                (match.x + match.width, match.y + match.height),
                color,
                2,
            )
            label = f"{match.label} {match.confidence:.2f}".strip()
            cv2.putText(
                annotated,
                label,
                (match.x, max(match.y - 8, 0)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1,
                cv2.LINE_AA,
            )
        return annotated

    @staticmethod
    def _non_max_suppression(
        matches: list[MatchResult],
        overlap_threshold: float = 0.5,
    ) -> list[MatchResult]:
        if not matches:
            return []

        matches = sorted(matches, key=lambda m: m.confidence, reverse=True)
        kept: list[MatchResult] = []

        for candidate in matches:
            if all(
                Recognizer._iou(candidate, existing) < overlap_threshold for existing in kept
            ):
                kept.append(candidate)
        return kept

    @staticmethod
    def _iou(a: MatchResult, b: MatchResult) -> float:
        ax2, ay2 = a.x + a.width, a.y + a.height
        bx2, by2 = b.x + b.width, b.y + b.height

        inter_x1 = max(a.x, b.x)
        inter_y1 = max(a.y, b.y)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)

        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter_area = inter_w * inter_h

        if inter_area == 0:
            return 0.0

        union = a.width * a.height + b.width * b.height - inter_area
        return inter_area / union if union > 0 else 0.0
