#!/usr/bin/env python3
"""
Log in to Zehitomo once and save a Camoufox (Firefox) profile.

Chrome profiles under ``profiles/<name>/`` are not used here — use a separate
``profiles/<name>_camoufox/`` directory.

Usage (repo root):
    pip install 'camoufox[geoip]>=0.5.9'
    python -m camoufox fetch          # one-time browser download
    python hardcoded/login_camoufox.py alamin
    python -m hardcoded.login_camoufox alamin   # equivalent

If ``camoufox fetch`` hits GitHub 403 rate limit, set GITHUB_TOKEN in .env or:

    export GITHUB_TOKEN=ghp_xxxx
    python -m camoufox fetch
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_HARDCODED = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# ``python hardcoded/login_camoufox.py`` puts hardcoded/ on sys.path[0] and
# shadows the pip package ``camoufox`` with hardcoded/camoufox.py.
if sys.path and Path(sys.path[0]).resolve() == _HARDCODED:
    sys.path.pop(0)

START_URL = "https://www.zehitomo.com/"


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python hardcoded/login_camoufox.py <profile_name>")
        raise SystemExit(1)
    name = sys.argv[1]

    from hardcoded.camoufox import camoufox_persistent, ensure_camoufox_browser

    ensure_camoufox_browser(auto_fetch=True)
    print(
        "Opening Camoufox — log in to Zehitomo (and optionally Google at "
        "https://www.google.co.jp for profile search), then return here."
    )
    with camoufox_persistent(name, headless=False) as (_ctx, page):
        page.goto(START_URL, wait_until="domcontentloaded", timeout=60_000)
        try:
            input("Press ENTER when login is complete and the site looks normal: ")
        except EOFError:
            page.wait_for_timeout(120_000)
    print("Camoufox profile saved.")


if __name__ == "__main__":
    main()