"""Structured rotating file logging configuration for PyClassWiz Pro."""

from __future__ import annotations

import logging
import os
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path


def get_log_path() -> Path:
    """Return the platform-appropriate log file path under %LOCALAPPDATA% (or temp fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        log_dir = Path(base) / "PyClassWizPro" / "logs"
    else:
        log_dir = Path(tempfile.gettempdir()) / "PyClassWizPro" / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir / "app.log"
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "pyclasswiz_app.log"
        return fallback


def setup_logging(level: int = logging.INFO) -> Path:
    """Configure root 'pyclasswiz' logger with a rotating file handler and warning stream handler."""
    logger = logging.getLogger("pyclasswiz")
    logger.setLevel(level)
    log_path = get_log_path()

    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        try:
            fh = RotatingFileHandler(log_path, maxBytes=1_048_576, backupCount=3, encoding="utf-8")
            fh.setLevel(level)
            fh.setFormatter(fmt)
            logger.addHandler(fh)
        except OSError:
            pass

        sh = logging.StreamHandler()
        sh.setLevel(logging.WARNING)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return log_path
