"""Shared pytest setup. Adds project root to sys.path so `import config` etc. work
the same way as when running `python main.py` from the repo root."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
