"""CLI/desktop entrypoint for Universal OBD2 Scanner."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from obdscanner import __app_name__
from obdscanner.config import load_config
from obdscanner.gui.main_window import MainWindow
from obdscanner.utils.exceptions import ConfigurationError
from obdscanner.utils.logger import setup_logging


def main() -> int:
    """Launch the Universal OBD2 Scanner desktop application."""
    setup_logging(level=logging.INFO, log_dir=Path("data/logs"), enable_comm_file=True)
    try:
        config = load_config()
    except ConfigurationError:
        from obdscanner.config import AppConfig

        config = AppConfig()

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    window = MainWindow(config=config)
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())

