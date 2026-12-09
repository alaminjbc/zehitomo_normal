#!/usr/bin/env python3
"""Download the Camoufox Firefox binary (``python -m camoufox fetch`` wrapper)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> None:
    from app.services.camoufox_browser import ensure_camoufox_browser

    path = ensure_camoufox_browser(auto_fetch=True)
    print(f"Camoufox browser ready: {path}")


if __name__ == "__main__":
    main()