"""
main.py
=======
Entry point for Local Data Collector.

Import order is intentional:
  1. endpoints.fetchers  — registers all endpoints against the registry
                           (side-effect import; must happen before the GUI reads it)
  2. gui.app             — builds the window
"""

import sys

from PyQt5.QtWidgets import QApplication

# 1. Register all endpoints
import endpoints.fetchers  # noqa: F401

# 2. GUI
from gui.app import MainWindow, apply_theme


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Delta Local Data Collector")
    apply_theme(app)
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()