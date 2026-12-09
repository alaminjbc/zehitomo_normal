#!/usr/bin/env python3
"""
Open an existing Zehitomo *request* page (contractor list), click each pro in
``[data-test-id='apply-list']``, record URLs + chat scrape, then keep the
browser session alive (default 60 min).

Use after discovery or when you already have a request URL.

Example:
    python hardcoded/explore_contractors.py --profile tasnia1 \\
      --request-url 'https://www.zehitomo.com/request/6b191f399885b4f77deadbf0'
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.browser import GOOGLE_BETWEEN_NAMES_S  # noqa: E402
from hardcoded.contractor_extract import scrape_open_contractor  # noqa: E402
from hardcoded.google_lookup import find_url_to_access_to_contractor_sync  # noqa: E402

APPLY_LIST_SEL = "[data-test-id='apply-list']"
CONTRACTOR_ITEM_SEL = "react-apply-list-item"
OUTPUT_DIR = ROOT / "output"
DOCS_DIR = ROOT / "docs" / "locators"
SCREEN_DIR = DOCS_DIR / "screenshots"

LIST_ITEMS_JS = """
() => {
  const root = document.querySelector('[data-test-id="apply-list"]');
  const nodes = root
    ? [...root.querySelectorAll('react-apply-list-item')]
  : [...document.querySelectorAll('react-apply-list-item')];
  return nodes.map((el, index) => {
    const text = (el.innerText || '').trim().replace(/\\s+/g, ' ');
    const hrefs = [...el.querySelectorAll('a[href]')].map((a) => a.href);
    return { index, text: text.slice(0, 300), hrefs };
  });
}
"""


def _normalize(s: str) -> str:
    return " ".join((s or "").split())


def dismiss_overlays(page, rounds: int = 12) -> list[str]:
    """Rating tutorial (はじめる), coach marks (次へ), close buttons."""
    notes: list[str] = []
    for _ in range(rounds):
        clicked = False
        for label in ("はじめる", "次へ", "OK", "閉じる", "スキップ"):
            try:
                btn = page.get_by_role("button", name=label)
                if btn.count() and btn.first.is_visible():
                    btn.first.click(timeout=2500)
                    notes.append(label)
                    clicked = True
                    page.wait_for_timeout(600)
            except Exception:
                pass
        for sel in (
            "button[aria-label='Close']",
            "button[aria-label='閉じる']",
            "[class*='Modal'] button[class*='Close']",
            "[data-test-id='request-form-modal'] button[class*='Close']",
        ):
            loc = page.locator(sel)
            if not loc.count():
                continue
            try:
                if loc.first.is_visible():
                    loc.first.click(timeout=2000)
                    notes.append(f"close:{sel}")
                    clicked = True
                    page.wait_for_timeout(500)
            except Exception:
                continue
        if not clicked:
            break
    return notes


def contractor_items(page):
    loc = page.locator(CONTRACTOR_ITEM_SEL)
    if loc.count():
        return loc
    return page.locator(f"{APPLY_LIST_SEL} {CONTRACTOR_ITEM_SEL}")


def wait_apply_list(page, timeout_ms: int = 60_000) -> None:
    page.locator(APPLY_LIST_SEL).wait_for(state="visible", timeout=timeout_ms)
    contractor_items(page).first.wait_for(state="visible", timeout=timeout_ms)


def scroll_apply_list_load_all(page, rounds: int = 20) -> int:
    """
    Scroll the left apply-list so lazy/virtualized rows enter the DOM.

    Zehitomo often only mounts ~3 visible rows until you scroll — without this
    we stop at 3 even when 4+ contractors exist.
    """
    root = page.locator(APPLY_LIST_SEL)
    if not root.count():
        return contractor_items(page).count()

    last = -1
    stable = 0
    for _ in range(rounds):
        count = contractor_items(page).count()
        if count == last:
            stable += 1
            if stable >= 3:
                break
        else:
            stable = 0
            last = count
        try:
            root.first.evaluate(
                """(el) => {
                  const pane =
                    el.querySelector('[class*="scroll"]') ||
                    el.querySelector('[style*="overflow"]') ||
                    el;
                  pane.scrollTop = Math.min(
                    pane.scrollTop + Math.max(pane.clientHeight, 240),
                    pane.scrollHeight
                  );
                }"""
            )
        except Exception:
            try:
                items = contractor_items(page)
                if items.count():
                    items.last.scroll_into_view_if_needed()
            except Exception:
                pass
        page.wait_for_timeout(400)

    # Back to top so probe starts at the first contractor
    try:
        root.first.evaluate(
            """(el) => {
              const pane =
                el.querySelector('[class*="scroll"]') ||
                el.querySelector('[style*="overflow"]') ||
                el;
              pane.scrollTop = 0;
            }"""
        )
        page.wait_for_timeout(300)
    except Exception:
        pass

    count = contractor_items(page).count()
    print(f"[contractors] apply-list loaded: {count} item(s)")
    return count


@contextmanager
def google_chrome_page(profile_name: str, enabled: bool) -> Iterator:
    """Separate Chrome CDP tab for Google (Camoufox/Firefox usually hits /sorry)."""
    if not enabled:
        yield None
        return

    from playwright.sync_api import sync_playwright

    from app.services.browser import profile_path, start_chrome_cdp, stop_chrome_cdp

    profile = profile_path(profile_name)
    if not profile.is_dir():
        raise FileNotFoundError(
            f"Chrome profile required for Google but missing: {profile}\n"
            f"Run: python login_profile.py {profile_name}\n"
            "Or set zehitomo_browser to chrome in rotate_config.json "
            "(one Chrome window for Zehitomo + Google, like the agent scraper)."
        )

    cdp = start_chrome_cdp(profile)
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp.port}")
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            gpage = ctx.pages[0] if ctx.pages else ctx.new_page()
            print(f"Google lookup → Chrome CDP profile: {profile.resolve()}")
            yield gpage
            browser.close()
    finally:
        stop_chrome_cdp(cdp)


def probe_all_contractors(
    page,
    request_url: str,
    max_items: int | None,
    *,
    google_profile: bool = True,
    google_max_queries: int = 2,
    google_page=None,
    google_wait_captcha: bool = False,
    google_pause_seconds: float = 25.0,
) -> list[dict]:
    wait_apply_list(page)
    dismiss_overlays(page)
    scroll_apply_list_load_all(page)
    list_meta = page.evaluate(LIST_ITEMS_JS)
    if not isinstance(list_meta, list):
        list_meta = []

    items = contractor_items(page)
    count = items.count()
    # No default cap — scrape every list item. Optional max_items only from CLI.
    if max_items is not None and max_items > 0:
        count = min(count, max_items)

    print(f"[contractors] probing {count} list item(s)" + (
        f" (capped by max_items={max_items})" if max_items else ""
    ))
    results: list[dict] = []
    for i in range(count):
        dismiss_overlays(page)
        # Re-query locator each round — DOM may remount after chat/Google navigation
        items = contractor_items(page)
        if i >= items.count():
            scroll_apply_list_load_all(page)
            items = contractor_items(page)
            if i >= items.count():
                print(f"[contractors] only {items.count()} item(s) in DOM at index {i} — stop")
                break
        item = items.nth(i)
        item.scroll_into_view_if_needed()
        preview = _normalize(item.inner_text())[:200]
        list_hrefs = list_meta[i].get("hrefs", []) if i < len(list_meta) else []

        item.click(timeout=15_000)
        page.wait_for_timeout(2500)
        dismiss_overlays(page)

        shot_prof = SCREEN_DIR / f"contractor_probe_{i:02d}_profile.png"
        detail = scrape_open_contractor(
            page,
            preview,
            profile_screenshot=str(shot_prof),
        )
        row = {
            "index": i,
            "list_text": preview,
            "list_hrefs": list_hrefs,
            "url_after_click": page.url,
            **detail,
        }
        results.append(row)

        shot = SCREEN_DIR / f"contractor_probe_{i:02d}.png"
        page.screenshot(path=str(shot), full_page=False)
        row["screenshot_chat"] = str(shot.relative_to(ROOT))
        if detail.get("profile_sidebar_opened") and shot_prof.is_file():
            row["screenshot_profile"] = str(shot_prof.relative_to(ROOT))

        profile_url = ""
        if google_profile:
            name_for_google = detail.get("contractor_name") or preview
            if i > 0 and google_pause_seconds > 0:
                print(
                    f"[profile-url] pause {google_pause_seconds:g}s before "
                    f"Google search ({i + 1}/{count})…"
                )
                page.wait_for_timeout(int(google_pause_seconds * 1000))
            search_page = google_page if google_page is not None else page
            separate_google = google_page is not None
            goog = find_url_to_access_to_contractor_sync(
                search_page,
                name_for_google,
                request_url,
                max_queries=google_max_queries,
                navigate_back=not separate_google,
                wait_captcha=google_wait_captcha,
            )
            blocked = bool(goog.get("google_blocked"))
            row["url_to_access_to_contractor"] = (
                "" if blocked else (goog.get("url_to_access_to_contractor") or "")
            )
            row["google_search_query"] = goog.get("search_query") or ""
            row["google_blocked"] = blocked
            row["profile_url_how"] = (
                "skipped_google_sorry" if blocked else (goog.get("how") or "")
            )
            profile_url = row["url_to_access_to_contractor"]
            if blocked:
                print(
                    f"[profile-url] contractor {i + 1}/{count}: Google blocked — "
                    "profile URL left blank, continuing"
                )
            elif i < count - 1:
                wait_ms = int(GOOGLE_BETWEEN_NAMES_S * 1000)
                (google_page or page).wait_for_timeout(wait_ms)

        print(
            f"  [{i + 1}/{count}] {detail.get('contractor_name', preview)[:40]!r} "
            f"phone={detail.get('phone_number')!r} email={detail.get('email')!r} "
            f"location={detail.get('location')!r} "
            f"sidebar={detail.get('profile_sidebar_opened')} "
            f"profile_url={profile_url!r}"
        )

        page.goto(request_url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(2000)
        wait_apply_list(page, timeout_ms=30_000)

    return results


def default_request_url_from_docs() -> str | None:
    md = DOCS_DIR / "04-contractor-ui.md"
    if not md.is_file():
        return None
    m = re.search(r"\*\*URL:\*\* `(https://[^`]+)`", md.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe each contractor on a request page")
    parser.add_argument("--profile", default="tasnia1")
    parser.add_argument(
        "--chrome",
        action="store_true",
        help="Use Chrome CDP (default: Camoufox)",
    )
    parser.add_argument(
        "--request-url",
        default="",
        help="Request page with apply-list (default: latest docs/locators/04-contractor-ui.md)",
    )
    parser.add_argument(
        "--hold-minutes",
        type=float,
        default=60.0,
        help="Keep browser open on request page after probing (default 60)",
    )
    parser.add_argument("--max-contractors", type=int, default=None)
    parser.add_argument(
        "--no-google-profile",
        action="store_true",
        help="Skip Google search for zehitomo.com/profile URLs (default: run lookup)",
    )
    parser.add_argument(
        "--google-max-queries",
        type=int,
        default=2,
        help="Max Google query variants per contractor (default 2)",
    )
    parser.add_argument(
        "--google-chrome",
        action="store_true",
        help="Google in Chrome CDP (profiles/NAME/) instead of same Camoufox window",
    )
    parser.add_argument(
        "--google-wait-captcha",
        action="store_true",
        help="Pause for manual Google captcha solve in the browser",
    )
    parser.add_argument(
        "--google-pause-seconds",
        type=float,
        default=25.0,
        help="Wait before each contractor Google search after the first (default 25)",
    )
    args = parser.parse_args()
    use_camoufox = not args.chrome  # default Camoufox — same profile as login_camoufox

    request_url = (args.request_url or "").strip() or default_request_url_from_docs()
    if not request_url:
        raise SystemExit("Pass --request-url or run discover_locators first (04-contractor-ui.md)")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    SCREEN_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_json = OUTPUT_DIR / f"contractor_probe_{args.profile}_{stamp}.json"

    google_via_chrome = (
        bool(args.google_chrome) and not args.no_google_profile and not args.chrome
    )

    if use_camoufox:
        from hardcoded.camoufox import camoufox_persistent

        print(f"Camoufox → {request_url}")
        with google_chrome_page(args.profile, google_via_chrome) as gpage:
            with camoufox_persistent(args.profile, headless=False) as (_ctx, page):
                _run(page, request_url, args, out_json, google_page=gpage)
    else:
        from playwright.sync_api import sync_playwright

        from app.services.browser import profile_path, start_chrome_cdp, stop_chrome_cdp

        profile = profile_path(args.profile)
        if not profile.is_dir():
            raise SystemExit(f"Chrome profile missing: {profile}")
        cdp = start_chrome_cdp(profile)
        try:
            with sync_playwright() as p:
                browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp.port}")
                ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                _run(page, request_url, args, out_json, google_page=None)
                browser.close()
        finally:
            stop_chrome_cdp(cdp)


def _run(page, request_url: str, args, out_json: Path, *, google_page=None) -> None:
    page.goto(request_url, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(2000)

    overlay = dismiss_overlays(page)
    print("Overlays dismissed:", overlay or "(none)")

    rows = probe_all_contractors(
        page,
        request_url,
        args.max_contractors,
        google_profile=not args.no_google_profile,
        google_max_queries=max(1, args.google_max_queries),
        google_page=google_page,
        google_wait_captcha=bool(args.google_wait_captcha),
        google_pause_seconds=max(0.0, args.google_pause_seconds),
    )
    payload = {
        "request_url": request_url,
        "profile": args.profile,
        "probe_at": out_json.stem,
        "contractor_count": len(rows),
        "contractors": rows,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {out_json}")

    md = DOCS_DIR / "06-contractor-probe.md"
    md.write_text(
        "# 06 — Contractor probe (all list items)\n\n"
        f"- **Request:** `{request_url}`\n"
        f"- **JSON:** `{out_json.relative_to(ROOT)}`\n"
        f"- **Count:** {len(rows)}\n\n"
        "```json\n"
        + json.dumps(rows, ensure_ascii=False, indent=2)[:12000]
        + "\n```\n",
        encoding="utf-8",
    )
    print(f"Wrote {md}")

    page.goto(request_url, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(1500)
    dismiss_overlays(page)

    hold_ms = int(args.hold_minutes * 60 * 1000)
    print(
        f"\n*** Keeping this browser on the request page for {args.hold_minutes:g} minutes. ***\n"
        "Do not close the window — session may be limited.\n"
        "Press Ctrl+C in the terminal to end early.\n"
    )
    try:
        page.wait_for_timeout(hold_ms)
    except KeyboardInterrupt:
        print("\nHold ended (Ctrl+C).")
    print("Done.")


if __name__ == "__main__":
    main()