#!/usr/bin/env python3
"""
Time each step of the **production** Google profile lookup
(``hardcoded/google_lookup.py`` — same as the scraper when ``google_chrome: true``).

Examples (repo root, quit Chrome with Cmd+Q first):

    python google_lookup_timed_test.py --profile hasan2 --name "GRSさん"
    python google_lookup_timed_test.py --name 本田 --name "トシテックさん"

Wall-clock lines are prefixed with ``[timing]``. Built-in sleeps and navigations
from ``google_lookup`` are included so you can see what dominates (SERP settle,
opening category pages, go_back, etc.).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.browser import (  # noqa: E402
    GOOGLE_BETWEEN_NAMES_S,
    GOOGLE_BETWEEN_QUERIES_S,
    GOOGLE_SERP_SETTLE_S,
    google_profile_search_queries,
)

# ---------------------------------------------------------------------------
# Timing hooks (patch production helpers before / during lookup)
# ---------------------------------------------------------------------------

_orig_sleep: Callable[[float], None] | None = None
_hooks_installed = False


def _log_timing(msg: str) -> None:
    print(msg, flush=True)


def _install_timing_hooks() -> None:
    global _hooks_installed, _orig_sleep
    if _hooks_installed:
        return

    import hardcoded.google_lookup as gl

    _orig_sleep = time.sleep

    def timed_sleep(seconds: float) -> None:
        assert _orig_sleep is not None
        if seconds < 0.5:
            _orig_sleep(seconds)
            return
        label = f"sleep({seconds:g}s)"
        if seconds == GOOGLE_SERP_SETTLE_S:
            label = f"SERP settle sleep({GOOGLE_SERP_SETTLE_S}s)"
        elif seconds == GOOGLE_BETWEEN_QUERIES_S:
            label = f"between-queries sleep({GOOGLE_BETWEEN_QUERIES_S}s)"
        t0 = time.perf_counter()
        _log_timing(f"  [timing] {label} …")
        _orig_sleep(seconds)
        _log_timing(f"  [timing] {label} done (+{time.perf_counter() - t0:.2f}s wall)")

    def timed_goto(page, url: str, *, settle_s: float = 1.2) -> None:
        short = url if len(url) <= 96 else url[:93] + "..."
        t0 = time.perf_counter()
        _log_timing(f"  [timing] goto settle={settle_s:g}s → {short!r}")
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)
        assert _orig_sleep is not None
        _orig_sleep(settle_s)
        _log_timing(
            f"  [timing] goto done (+{time.perf_counter() - t0:.2f}s wall) "
            f"url={page.url!r}"
        )

    time.sleep = timed_sleep  # noqa: A001 — intentional patch for google_lookup
    gl.time.sleep = timed_sleep
    gl._pw_goto_sync = timed_goto
    _hooks_installed = True


def _wrap_page_go_back(page: Any) -> Any:
    """Wrap Playwright page so go_back() is timed (organic SERP retries)."""
    orig = page.go_back

    def timed_go_back(**kwargs: Any) -> Any:
        t0 = time.perf_counter()
        _log_timing("  [timing] page.go_back …")
        try:
            return orig(**kwargs)
        finally:
            _log_timing(
                f"  [timing] page.go_back done (+{time.perf_counter() - t0:.2f}s wall)"
            )

    page.go_back = timed_go_back  # type: ignore[method-assign]
    return page


def lookup_with_timing(page: Any, name: str, *, max_queries: int | None) -> dict:
    from hardcoded.google_lookup import lookup_zehitomo_profile_url_sync

    page = _wrap_page_go_back(page)
    t0 = time.perf_counter()
    _log_timing(f"[timing] lookup_zehitomo_profile_url_sync({name!r}) start")
    result = lookup_zehitomo_profile_url_sync(
        page,
        name,
        max_queries=max_queries,
        wait_captcha=False,
    )
    _log_timing(
        f"[timing] lookup finished in {time.perf_counter() - t0:.2f}s "
        f"url={result.get('url') or '(none)'!r} how={result.get('how')!r}"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark production hardcoded/google_lookup.py with per-step timing."
    )
    parser.add_argument(
        "--profile",
        default="hasan2",
        help="Chrome profile folder under profiles/<name>/ (default: hasan2)",
    )
    parser.add_argument(
        "--name",
        action="append",
        default=None,
        help="Contractor name (repeat for multiple)",
    )
    parser.add_argument(
        "--max-queries",
        type=int,
        default=None,
        help="Cap Google query variants (default: auto in google_lookup)",
    )
    args = parser.parse_args()

    names = [n.strip() for n in (args.name or ["GRSさん"]) if n and n.strip()]
    if not names:
        raise SystemExit("Pass at least one --name.")

    _install_timing_hooks()

    from hardcoded.explore_contractors import google_chrome_page
    from hardcoded.google_lookup import _default_max_queries

    print("Module   : hardcoded/google_lookup.py (production)")
    print(f"Constants: SERP_SETTLE={GOOGLE_SERP_SETTLE_S}s  "
          f"BETWEEN_QUERIES={GOOGLE_BETWEEN_QUERIES_S}s  "
          f"BETWEEN_NAMES={GOOGLE_BETWEEN_NAMES_S}s")
    print("Quit Chrome completely (Cmd+Q) before this run.\n")

    with google_chrome_page(args.profile, enabled=True) as google_page:
        if google_page is None:
            raise SystemExit(
                f"Chrome profile missing: profiles/{args.profile}\n"
                f"Run: python login_profile.py {args.profile}"
            )

        for index, name in enumerate(names):
            if index:
                _log_timing(
                    f"[timing] pause {GOOGLE_BETWEEN_NAMES_S}s before next name …"
                )
                t_pause = time.perf_counter()
                time.sleep(GOOGLE_BETWEEN_NAMES_S)
                _log_timing(
                    f"[timing] pause done (+{time.perf_counter() - t_pause:.2f}s wall)"
                )

            limit = args.max_queries
            if limit is None:
                limit = _default_max_queries(name)
            queries = google_profile_search_queries(name)[: max(1, limit)]

            print(f"\n{'=' * 60}")
            print(f"Contractor: {name}")
            print(f"Queries   : {queries}")
            print("=" * 60)

            def _run(page: Any) -> dict:
                return lookup_with_timing(
                    page, name, max_queries=args.max_queries
                )

            total_t0 = time.perf_counter()
            if hasattr(google_page, "run"):
                result = google_page.run(_run)
            else:
                result = _run(google_page)

            print(f"\nResult    : url={result.get('url') or '(none)'}")
            print(f"            how={result.get('how')!r} query={result.get('query')!r}")
            print(f"            blocked={bool(result.get('blocked'))}")
            print(
                f"Total wall: {time.perf_counter() - total_t0:.2f}s "
                "(includes Chrome thread queue if Camoufox asyncio active)"
            )


if __name__ == "__main__":
    main()