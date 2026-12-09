#!/usr/bin/env python3
"""
Test Google → zehitomo.com/profile lookup (same code path as the scraper).

    python google_search_test.py --profile hasan2 --name 本田
    python google_search_test.py --name "CRサービスさん"

Quit Chrome completely (Cmd+Q) before running when using --profile.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.browser import GOOGLE_BETWEEN_NAMES_S  # noqa: E402
from hardcoded.explore_contractors import google_chrome_page  # noqa: E402
from hardcoded.google_lookup import lookup_zehitomo_profile_url_sync  # noqa: E402


def _lookup_on_page(page, name: str, *, max_queries: int | None) -> dict:
    return lookup_zehitomo_profile_url_sync(
        page,
        name,
        max_queries=max_queries,
        wait_captcha=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Test Google profile search (hardcoded/google_lookup.py)."
    )
    parser.add_argument(
        "--profile",
        default="hasan2",
        help="Chrome profile under profiles/<name>/ (default: hasan2)",
    )
    parser.add_argument(
        "--name",
        action="append",
        default=None,
        help="Contractor name; repeat for multiple",
    )
    parser.add_argument(
        "--max-queries",
        type=int,
        default=None,
        help="Cap query variants (default: 2, or 3 for short names like 本田)",
    )
    args = parser.parse_args()
    names = [n.strip() for n in (args.name or ["本田"]) if n and n.strip()]
    if not names:
        raise SystemExit("Pass at least one --name.")

    print("Using production lookup: hardcoded/google_lookup.py")
    print("Quit Chrome completely (Cmd+Q) before this run.\n")

    with google_chrome_page(args.profile, enabled=True) as google_page:
        if google_page is None:
            raise SystemExit(
                f"Chrome profile missing: profiles/{args.profile}\n"
                f"Run: python login_profile.py {args.profile}"
            )

        for index, name in enumerate(names):
            if index:
                pause = GOOGLE_BETWEEN_NAMES_S
                print(f"[profile-url] pause {pause}s before next name…")
                time.sleep(pause)
            print(f"\n=== {name} ===")
            if hasattr(google_page, "run"):
                result = google_page.run(
                    lambda p: _lookup_on_page(
                        p, name, max_queries=args.max_queries
                    )
                )
            else:
                result = _lookup_on_page(
                    google_page, name, max_queries=args.max_queries
                )
            print(f"url      : {result.get('url') or '(none)'}")
            print(f"how      : {result.get('how') or ''}")
            print(f"query    : {result.get('query') or ''}")
            print(f"blocked  : {bool(result.get('blocked'))}")


if __name__ == "__main__":
    main()