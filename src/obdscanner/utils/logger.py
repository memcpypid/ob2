"""Application logging setup and raw serial communication logger."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_LOGGER_NAME = "obdscanner"
COMM_LOGGER_NAME = "obdscanner.comm"

_DEFAULT_FORMAT = "%(asctime)s.%(msecs)03d | %(levelname)-8s | %(name)s | %(message)s"
_DEFAULT_DATEFMT = "%Y-%m-%d %H:%M:%S"


def setup_logging(
    level: int = logging.INFO,
    log_dir: Path | None = None,
    enable_comm_file: bool = False,
) -> logging.Logger:
    """Configure application logging with optional rotating log files."""
    logger = logging.getLogger(APP_LOGGER_NAME)
    logger.setLevel(level)

    if not logger.handlers:
        console = logging.StreamHandler()
        console.setLevel(level)
        console.setFormatter(logging.Formatter(_DEFAULT_FORMAT, datefmt=_DEFAULT_DATEFMT))
        logger.addHandler(console)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        app_log_path = (log_dir / "obdscanner.log").resolve()
        has_app_file = any(
            isinstance(h, RotatingFileHandler) and Path(h.baseFilename).resolve() == app_log_path
            for h in logger.handlers
        )
        if not has_app_file:
            file_handler = RotatingFileHandler(
                app_log_path,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(logging.Formatter(_DEFAULT_FORMAT, datefmt=_DEFAULT_DATEFMT))
            logger.addHandler(file_handler)

        if enable_comm_file:
            comm_logger = logging.getLogger(COMM_LOGGER_NAME)
            comm_logger.setLevel(logging.DEBUG)
            comm_log_path = (log_dir / "elm327_comm.log").resolve()
            has_comm_file = any(
                isinstance(h, RotatingFileHandler)
                and Path(h.baseFilename).resolve() == comm_log_path
                for h in comm_logger.handlers
            )
            if not has_comm_file:
                comm_handler = RotatingFileHandler(
                    comm_log_path,
                    maxBytes=5 * 1024 * 1024,
                    backupCount=5,
                    encoding="utf-8",
                )
                comm_handler.setLevel(logging.DEBUG)
                comm_handler.setFormatter(
                    logging.Formatter(_DEFAULT_FORMAT, datefmt=_DEFAULT_DATEFMT)
                )
                comm_logger.addHandler(comm_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced child logger under obdscanner."""
    if name.startswith(APP_LOGGER_NAME):
        return logging.getLogger(name)
    return logging.getLogger(f"{APP_LOGGER_NAME}.{name}")


def get_comm_logger() -> logging.Logger:
    """Return the dedicated raw TX/RX communication logger."""
    return logging.getLogger(COMM_LOGGER_NAME)

