from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: int
    y: int


@dataclass
class MatchResult:
    x: int
    y: int
    width: int
    height: int
    confidence: float
    label: str = ""

    @property
    def center(self) -> Point:
        return Point(self.x + self.width // 2, self.y + self.height // 2)
