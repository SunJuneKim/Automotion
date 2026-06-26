from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import yaml


class CaptureMode(str, Enum):
    FULL = "full"
    WINDOW = "window"
    REGION = "region"


@dataclass
class CaptureConfig:
    mode: CaptureMode = CaptureMode.REGION
    window_title: str = ""
    region: tuple[int, int, int, int] = (0, 0, 800, 600)
    fps: int = 30


@dataclass
class VisionConfig:
    templates_dir: Path = field(default_factory=lambda: Path("assets/templates"))
    default_threshold: float = 0.85


@dataclass
class InputConfig:
    backend: str = "pydirectinput"
    failsafe: bool = True
    click_delay_ms: int = 100


@dataclass
class EngineConfig:
    strategy: str = "example"
    preview_fps: int = 30
    action_cooldown_ms: int = 500


@dataclass
class AppConfig:
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    input: InputConfig = field(default_factory=InputConfig)
    engine: EngineConfig = field(default_factory=EngineConfig)

    @classmethod
    def load(cls, path: Path | str = "config.yaml") -> AppConfig:
        config_path = Path(path)
        if not config_path.exists():
            return cls()

        with config_path.open(encoding="utf-8") as f:
            data: dict[str, Any] = yaml.safe_load(f) or {}

        capture_data = data.get("capture", {})
        vision_data = data.get("vision", {})
        input_data = data.get("input", {})
        engine_data = data.get("engine", {})

        region = capture_data.get("region", [0, 0, 800, 600])
        return cls(
            capture=CaptureConfig(
                mode=CaptureMode(capture_data.get("mode", "region")),
                window_title=capture_data.get("window_title", ""),
                region=tuple(region),
                fps=capture_data.get("fps", 30),
            ),
            vision=VisionConfig(
                templates_dir=Path(vision_data.get("templates_dir", "assets/templates")),
                default_threshold=vision_data.get("default_threshold", 0.85),
            ),
            input=InputConfig(
                backend=input_data.get("backend", "pydirectinput"),
                failsafe=input_data.get("failsafe", True),
                click_delay_ms=input_data.get("click_delay_ms", 100),
            ),
            engine=EngineConfig(
                strategy=engine_data.get("strategy", "example"),
                preview_fps=engine_data.get("preview_fps", 30),
                action_cooldown_ms=engine_data.get("action_cooldown_ms", 500),
            ),
        )

    def save(self, path: Path | str = "config.yaml") -> None:
        config_path = Path(path)
        config_path.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "capture": {
                "mode": self.capture.mode.value,
                "window_title": self.capture.window_title,
                "region": list(self.capture.region),
                "fps": self.capture.fps,
            },
            "vision": {
                "templates_dir": str(self.vision.templates_dir),
                "default_threshold": self.vision.default_threshold,
            },
            "input": {
                "backend": self.input.backend,
                "failsafe": self.input.failsafe,
                "click_delay_ms": self.input.click_delay_ms,
            },
            "engine": {
                "strategy": self.engine.strategy,
                "preview_fps": self.engine.preview_fps,
                "action_cooldown_ms": self.engine.action_cooldown_ms,
            },
        }

        with config_path.open("w", encoding="utf-8") as f:
            yaml.dump(payload, f, allow_unicode=True, default_flow_style=False)
