#!/usr/bin/env python3
"""
Test Google → zehitomo.com/profile URL lookup only (no Zehitomo form scrape).

Examples (repo root):

  # Chrome — same as production when google_chrome: true
  python hardcoded/test_google_search.py --browser chrome --profile tasnia1 \\
    "CleanWork963さん" "おそうじ革命仙台泉八乙女店さん"

  # Camoufox — log in once, then warm Google before searching
  python hardcoded/login_camoufox.py tasnia1
  python hardcoded/test_google_search.py --browser camoufox --profile tasnia1 \\
    --warm-google "CleanWork963さん"

  # From a JSON file (list of { "contractor_name": "..." } or plain strings)
  python hardcoded/test_google_search.py --browser chrome --profile hasan2 --from-json names.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_HARDCODED = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if sys.path and Path(sys.path[0]).resolve() == _HARDCODED:
    sys.path.pop(0)

from hardcoded.camoufox import (  # noqa: E402
    camoufox_persistent,
    ensure_camoufox_browser,
    normalize_camoufox_profile_name,
)
from hardcoded.explore_contractors import google_chrome_page  # noqa: E402
from hardcoded.google_lookup import find_url_to_access_to_contractor_sync  # noqa: E402


def _load_names(from_json: str | None, positional: list[str]) -> list[str]:
    if from_json:
        path = Path(from_json)
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            names: list[str] = []
            for item in data:
                if isinstance(item, str):
                    names.append(item.strip())
                elif isinstance(item, dict):
                    names.append(
                        str(
                            item.get("contractor_name")
                            or item.get("name")
                            or ""
                        ).strip()
                    )
            return [n for n in names if n]
        raise SystemExit(f"{path}: expected a JSON array")
    return [n.strip() for n in positional if n.strip()]


def _run_one(
    page,
    name: str,
    *,
    return_url: str,
    max_queries: int,
    wait_captcha: bool,
    navigate_back: bool,
) -> dict:
    return find_url_to_access_to_contractor_sync(
        page,
        name,
        return_url,
        max_queries=max_queries,
        navigate_back=navigate_back,
        wait_captcha=wait_captcha,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Test Google profile URL search (hardcoded/google_lookup.py)."
    )
    parser.add_argument(
        "names",
        nargs="*",
        help="Contractor names (Japanese labels from chat/list are OK)",
    )
    parser.add_argument(
        "--from-json",
        metavar="FILE",
        help="JSON file: array of strings or objects with contractor_name",
    )
    parser.add_argument(
        "--profile",
        default="tasnia1",
        help="Profile base name (tasnia1 or tasnia1_camoufox)",
    )
    parser.add_argument(
        "--browser",
        choices=("chrome", "camoufox"),
        default="chrome",
        help="Where to run Google (default: chrome / Playwright CDP)",
    )
    parser.add_argument(
        "--return-url",
        default="",
        help="If set, navigate back after each search (Camoufox same-window only)",
    )
    parser.add_argument("--max-queries", type=int, default=2)
    parser.add_argument(
        "--wait-captcha",
        action="store_true",
        help="Pause on Google /sorry for manual solve",
    )
    parser.add_argument(
        "--pause-seconds",
        type=float,
        default=25.0,
        help="Wait between names after the first (default 25)",
    )
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="Write results JSON (default: print only)",
    )
    parser.add_argument(
        "--warm-google",
        action="store_true",
        help="Camoufox only: open google.co.jp first (login / reduce /sorry)",
    )
    args = parser.parse_args()

    names = _load_names(args.from_json, args.names)
    if not names:
        parser.error("Pass contractor name(s) or --from-json")

    base = normalize_camoufox_profile_name(args.profile)
    return_url = (args.return_url or "").strip()
    results: list[dict] = []

    def run_batch(page, *, navigate_back: bool) -> None:
        for i, name in enumerate(names):
            if i > 0 and args.pause_seconds > 0:
                print(f"[test-google] pause {args.pause_seconds:g}s…")
                time.sleep(args.pause_seconds)
            print(f"\n--- [{i + 1}/{len(names)}] {name!r} ---")
            row = _run_one(
                page,
                name,
                return_url=return_url or "about:blank",
                max_queries=max(1, args.max_queries),
                wait_captcha=bool(args.wait_captcha),
                navigate_back=navigate_back and bool(return_url),
            )
            results.append(row)
            url = row.get("url_to_access_to_contractor") or ""
            blocked = row.get("google_blocked")
            print(
                f"Result: url={url or '(blank)'} blocked={blocked} "
                f"how={row.get('how')!r}"
            )

    if args.browser == "chrome":
        print(f"Google test → Chrome profile: profiles/{base}/")
        print("Log in first: python login_profile.py", base)
        with google_chrome_page(base, enabled=True) as page:
            if page is None:
                raise SystemExit(
                    f"Chrome profile missing: {ROOT / 'profiles' / base}\n"
                    f"Run: python login_profile.py {base}"
                )
            run_batch(page, navigate_back=False)
    else:
        print(f"Google test → Camoufox profile: profiles/{base}_camoufox/")
        print(f"Zehitomo/Google login: python hardcoded/login_camoufox.py {base}")
        ensure_camoufox_browser(auto_fetch=True)
        with camoufox_persistent(base, headless=False) as (_ctx, page):
            if args.warm_google:
                page.goto(
                    "https://www.google.co.jp",
                    wait_until="domcontentloaded",
                    timeout=90_000,
                )
                print(
                    "Warm Google: sign in or accept cookies in the Camoufox window if needed."
                )
                try:
                    input("Press ENTER when Google looks normal, then searches run: ")
                except EOFError:
                    time.sleep(20)
            run_batch(page, navigate_back=False)

    payload = {
        "profile": args.profile,
        "browser": args.browser,
        "names": names,
        "results": results,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        out = Path(args.output)
        out.write_text(text + "\n", encoding="utf-8")
        print(f"\nWrote {out.resolve()}")
    else:
        print("\n=== Summary ===")
        print(text)


if __name__ == "__main__":
    main()