#!/usr/bin/env python3
"""Automotion entry point."""

from __future__ import annotations

import logging
import sys

from PyQt6.QtWidgets import QApplication

from automotion.core.controller import AppController
from automotion.ui.main_window import MainWindow


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main() -> int:
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("Automotion")

    controller = AppController()
    window = MainWindow(controller)
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
