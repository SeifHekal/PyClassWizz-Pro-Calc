"""PyClassWiz Pro — Application Entry Point."""

from __future__ import annotations

import multiprocessing
import os

os.environ.setdefault("QT_API", "pyside6")

from ui.main_window import run_app

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(run_app())