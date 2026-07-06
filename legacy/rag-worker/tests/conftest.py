from __future__ import annotations

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
path = str(APP_ROOT)
if path not in sys.path:
    sys.path.insert(0, path)
