from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = str(ROOT / "apps/hermes-brain-api")
if path not in sys.path:
    sys.path.insert(0, path)
