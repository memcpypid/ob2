#!/usr/bin/env python3
"""Application launcher script for Universal OBD2 Scanner."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running directly via `python app.py` without editable install
_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from obdscanner.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())

