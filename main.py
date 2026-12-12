"""Entry point for the cross-platform desktop metronome."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from src.ui import MetronomeWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Metronome")
    window = MetronomeWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
