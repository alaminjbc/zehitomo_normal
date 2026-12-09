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
import queue
import re
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, TypeVar

_T = TypeVar("_T")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hardcoded.contractor_extract import (  # noqa: E402
    contractor_name_hint,
    scrape_open_contractor,
)
from hardcoded.google_names import is_plausible_contractor_google_name  # noqa: E402
from hardcoded.google_lookup import find_url_to_access_to_contractor_sync  # noqa: E402

APPLY_LIST_SEL = "[data-test-id='apply-list']"
CONTRACTOR_ITEM_SEL = "react-apply-list-item"


def log_contractor_step(msg: str) -> None:
    print(f"[contractors] {msg}", flush=True)


def _asyncio_loop_running() -> bool:
    try:
        import asyncio

        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


class GoogleChromeSearchSession:
    """
    Chrome CDP Google tab on a worker thread.

    Camoufox leaves a running asyncio loop on the main thread; nested
    ``sync_playwright()`` there raises "use Async API instead".
    """

    def __init__(self, profile_name: str):
        self._profile_name = profile_name
        self._work: queue.Queue | None = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._init_error: BaseException | None = None

    def start(self) -> None:
        self._work = queue.Queue()
        self._thread = threading.Thread(
            target=self._worker,
            name="google-chrome-cdp",
            daemon=True,
        )
        self._thread.start()
        self._ready.wait()
        if self._init_error is not None:
            raise self._init_error

    def run(self, fn: Callable[[Any], _T]) -> _T:
        if self._work is None:
            raise RuntimeError("GoogleChromeSearchSession not started")
        resp: queue.Queue = queue.Queue(maxsize=1)
        self._work.put((fn, resp))
        ok, val = resp.get()
        if not ok:
            raise val
        return val

    def close(self) -> None:
        if self._work is not None:
            self._work.put(None)
        if self._thread is not None:
            self._thread.join(timeout=120)

    def _worker(self) -> None:
        from playwright.sync_api import sync_playwright

        from app.services.browser import profile_path, start_chrome_cdp, stop_chrome_cdp

        cdp = None
        try:
            profile = profile_path(self._profile_name)
            if not profile.is_dir():
                raise FileNotFoundError(
                    f"Chrome profile missing ({profile}). "
                    f"Log in: python login_profile.py {self._profile_name}"
                )
            cdp = start_chrome_cdp(profile)
            with sync_playwright() as p:
                browser = p.chromium.connect_over_cdp(
                    f"http://127.0.0.1:{cdp.port}"
                )
                ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                gpage = ctx.pages[0] if ctx.pages else ctx.new_page()
                log_contractor_step(
                    f"Google → Chrome CDP ready (profile={profile.resolve()})"
                )
                self._ready.set()
                while True:
                    item = self._work.get()
                    if item is None:
                        break
                    fn, resp = item
                    try:
                        resp.put((True, fn(gpage)))
                    except BaseException as exc:
                        resp.put((False, exc))
                browser.close()
        except BaseException as exc:
            self._init_error = exc
            self._ready.set()
        finally:
            if cdp is not None:
                stop_chrome_cdp(cdp)
                log_contractor_step("Google Chrome CDP stopped")


def _run_google_profile_lookup(
    google_page: Any,
    *,
    name: str,
    request_url: str,
    google_max_queries: int | None,
    google_wait_captcha: bool,
    separate_google: bool,
) -> dict[str, Any]:
    def _do(gpage: Any) -> dict[str, Any]:
        return find_url_to_access_to_contractor_sync(
            gpage,
            name,
            request_url,
            max_queries=google_max_queries,
            navigate_back=not separate_google,
            wait_captcha=google_wait_captcha,
        )

    if isinstance(google_page, GoogleChromeSearchSession):
        return google_page.run(_do)
    return _do(google_page)


def _google_wait_ms(google_page: Any | None, fallback_page: Any, ms: int) -> None:
    if google_page is None:
        fallback_page.wait_for_timeout(ms)
        return

    if isinstance(google_page, GoogleChromeSearchSession):
        google_page.run(lambda g: g.wait_for_timeout(ms))
        return

    google_page.wait_for_timeout(ms)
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

    from app.services.browser import profile_path

    profile = profile_path(profile_name)
    if not profile.is_dir():
        log_contractor_step(
            f"Google: Chrome profile missing ({profile}) — "
            f"run: python login_profile.py {profile_name} "
            "(else Google uses Camoufox → more /sorry)"
        )
        yield None
        return

    if _asyncio_loop_running():
        log_contractor_step(
            "asyncio loop active (Camoufox) — starting Google Chrome on worker thread"
        )
        session = GoogleChromeSearchSession(profile_name)
        session.start()
        try:
            yield session
        finally:
            session.close()
        return

    from playwright.sync_api import sync_playwright

    from app.services.browser import start_chrome_cdp, stop_chrome_cdp

    cdp = start_chrome_cdp(profile)
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp.port}")
            ctx = browser.contexts[0] if browser.contexts else browser.new_context()
            gpage = ctx.pages[0] if ctx.pages else ctx.new_page()
            log_contractor_step(
                f"Google → Chrome CDP profile: {profile.resolve()}"
            )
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
    google_max_queries: int | None = None,
    google_page=None,
    google_wait_captcha: bool = False,
    google_pause_seconds: float = 25.0,
) -> list[dict]:
    log_contractor_step(f"request page: {request_url}")
    log_contractor_step("wait for apply-list …")
    wait_apply_list(page)
    overlay_notes = dismiss_overlays(page)
    if overlay_notes:
        log_contractor_step(f"dismissed overlays: {overlay_notes}")
    loaded = scroll_apply_list_load_all(page)
    log_contractor_step(f"apply-list scroll complete ({loaded} item(s) in DOM)")
    list_meta = page.evaluate(LIST_ITEMS_JS)
    if not isinstance(list_meta, list):
        list_meta = []

    items = contractor_items(page)
    count = items.count()
    # No default cap — scrape every list item. Optional max_items only from CLI.
    if max_items is not None and max_items > 0:
        count = min(count, max_items)

    log_contractor_step(
        "probing "
        f"{count} list item(s)"
        + (f" (capped by max_items={max_items})" if max_items else "")
        + (f" | Google={'Chrome CDP' if google_page is not None else 'same browser'}" if google_profile else " | Google=off")
    )
    log_contractor_step(
        "order: each contractor → click → scrape name/chat/sidebar "
        "→ Google profile URL → back to list → next"
    )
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

        log_contractor_step(
            f"[{i + 1}/{count}] click list item — preview={preview[:80]!r}"
        )
        item.click(timeout=15_000)
        page.wait_for_timeout(2500)
        log_contractor_step(
            f"[{i + 1}/{count}] after click → url={page.url!r}"
        )
        more_overlays = dismiss_overlays(page)
        if more_overlays:
            log_contractor_step(
                f"[{i + 1}/{count}] dismissed overlays: {more_overlays}"
            )

        shot_prof = SCREEN_DIR / f"contractor_probe_{i:02d}_profile.png"
        log_contractor_step(f"[{i + 1}/{count}] scrape chat + profile sidebar …")
        detail = scrape_open_contractor(
            page,
            preview,
            profile_screenshot=str(shot_prof),
        )
        log_contractor_step(
            f"[{i + 1}/{count}] scrape done — name={detail.get('contractor_name')!r} "
            f"sidebar={detail.get('profile_sidebar_opened')} "
            f"phone={detail.get('phone_number')!r} email={detail.get('email')!r}"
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
            if not is_plausible_contractor_google_name(name_for_google):
                name_for_google = contractor_name_hint(preview)
            separate_google = google_page is not None
            log_contractor_step(
                f"[{i + 1}/{count}] Google profile lookup for {name_for_google!r} …"
            )
            goog = _run_google_profile_lookup(
                google_page if separate_google else page,
                name=name_for_google,
                request_url=request_url,
                google_max_queries=google_max_queries,
                google_wait_captcha=google_wait_captcha,
                separate_google=separate_google,
            )
            log_contractor_step(
                f"[{i + 1}/{count}] Google result — blocked={bool(goog.get('google_blocked'))} "
                f"how={goog.get('how')!r} query={goog.get('search_query')!r}"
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
            elif i < count - 1 and google_pause_seconds > 0:
                wait_ms = int(google_pause_seconds * 1000)
                log_contractor_step(
                    f"pause {wait_ms // 1000}s before next contractor Google lookup"
                )
                _google_wait_ms(google_page, page, wait_ms)

        print(
            f"  [{i + 1}/{count}] {detail.get('contractor_name', preview)[:40]!r} "
            f"phone={detail.get('phone_number')!r} email={detail.get('email')!r} "
            f"location={detail.get('location')!r} "
            f"sidebar={detail.get('profile_sidebar_opened')} "
            f"profile_url={profile_url!r}"
        )

        log_contractor_step(f"[{i + 1}/{count}] back to request list → {request_url!r}")
        page.goto(request_url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(2000)
        wait_apply_list(page, timeout_ms=30_000)
        log_contractor_step(f"[{i + 1}/{count}] apply-list visible again")

    log_contractor_step(f"finished — {len(results)} contractor row(s)")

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