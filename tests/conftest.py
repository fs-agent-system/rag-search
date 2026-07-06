from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for rel in ("legacy/rag-api", "legacy/rag-worker"):
    path = str(ROOT / rel)
    if path not in sys.path:
        sys.path.insert(0, path)
