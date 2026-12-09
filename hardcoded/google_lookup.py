"""Google → zehitomo.com/profile lookup for the hardcoded Playwright/Camoufox pipeline."""

from __future__ import annotations

import time
from typing import Any

from app.services.browser import (
    GOOGLE_BETWEEN_QUERIES_S,
    GOOGLE_DISMISS_CONSENT_JS,
    GOOGLE_SERP_SETTLE_S,
    GOOGLE_TOP_RESULTS_JS,
    google_profile_search_queries,
    google_search_url,
    is_google_blocked,
    is_noise_serp_title,
    name_matches_text,
    parse_evaluate_result,
    pick_zehitomo_profile_from_serp,
    score_serp_candidate,
    strip_san_for_search,
)


def _pw_current_url(page) -> str:
    try:
        return page.url or ""
    except Exception:
        return ""


def _pw_goto_sync(page, url: str, *, settle_s: float = 1.2) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    time.sleep(settle_s)


def _pw_eval_sync(page, js: str, *args: Any) -> Any:
    try:
        raw = page.evaluate(js, *args) if args else page.evaluate(js)
    except Exception:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    return parse_evaluate_result(raw)


def _dismiss_google_consent_sync(page) -> None:
    try:
        consent = _pw_eval_sync(page, GOOGLE_DISMISS_CONSENT_JS)
        if isinstance(consent, dict) and consent.get("clicked"):
            print(f"[profile-url] dismissed Google consent: {consent}")
            time.sleep(1.5)
    except Exception:
        pass


def _wait_google_captcha_interactive(prompt: str) -> None:
    print("\n" + "!" * 60)
    print(prompt)
    print("Solve the captcha in the browser window, then press Enter here.")
    print("!" * 60)
    try:
        input()
    except EOFError:
        time.sleep(45)
    time.sleep(1.0)


def _google_blocked_payload(url: str) -> dict[str, Any]:
    return {
        "count": 0,
        "results": [],
        "profiles": [],
        "url": url,
        "serp_ok": False,
        "blocked": True,
    }


def _read_google_serp_sync(page) -> dict[str, Any]:
    serp = _pw_eval_sync(page, GOOGLE_TOP_RESULTS_JS)
    if not isinstance(serp, dict):
        serp = {}
    serp.setdefault("url", _pw_current_url(page))
    return serp


def _google_type_query_sync(page, query: str) -> bool:
    for selector in (
        'textarea[name="q"]',
        'input[name="q"]',
        'textarea[aria-label*="検索"]',
        'input[aria-label*="検索"]',
    ):
        loc = page.locator(selector)
        if not loc.count():
            continue
        try:
            box = loc.first
            box.click(timeout=5000)
            time.sleep(0.3)
            try:
                page.keyboard.press("Meta+a")
            except Exception:
                pass
            try:
                page.keyboard.press("Control+a")
            except Exception:
                pass
            page.keyboard.press("Backspace")
            box.type(query, delay=45)
            time.sleep(0.4)
            page.keyboard.press("Enter")
            return True
        except Exception:
            continue
    return False


def google_search_like_human_sync(
    page,
    query: str,
    *,
    wait_captcha: bool = False,
) -> dict[str, Any]:
    """
    Playwright-sync Google search — same flow as ``google_search_test.py``:

    google.co.jp → type query → Enter → wait ~4.5s → parse SERP.
    Falls back to direct /search URL if the box is missing.
    """
    print(f"[profile-url] search: {query!r}")

    _pw_goto_sync(page, "https://www.google.co.jp/", settle_s=1.2)
    _dismiss_google_consent_sync(page)

    page_url = _pw_current_url(page)
    if is_google_blocked(url=page_url):
        print(f"[profile-url] Google /sorry on homepage: {page_url}")
        if wait_captcha:
            _wait_google_captcha_interactive(
                "Google captcha on homepage — solve it, then press Enter."
            )
            page_url = _pw_current_url(page)
        if is_google_blocked(url=page_url):
            return _google_blocked_payload(page_url)

    if not _google_type_query_sync(page, query):
        print("[profile-url] search box missing — falling back to direct URL")
        _pw_goto_sync(page, google_search_url(query, basic_html=False), settle_s=1.0)

    _dismiss_google_consent_sync(page)
    if is_google_blocked(url=_pw_current_url(page)) and not wait_captcha:
        return _google_blocked_payload(_pw_current_url(page))

    print(f"[profile-url] waiting {GOOGLE_SERP_SETTLE_S}s for SERP…")
    time.sleep(GOOGLE_SERP_SETTLE_S)
    _dismiss_google_consent_sync(page)
    serp = _read_google_serp_sync(page)
    if is_google_blocked(serp):
        if wait_captcha:
            _wait_google_captcha_interactive(
                "Google captcha on SERP — solve it, wait for results, then Enter."
            )
            time.sleep(GOOGLE_SERP_SETTLE_S)
            serp = _read_google_serp_sync(page)
    return serp


def _row_dest_url(row: dict) -> str:
    return str(row.get("unwrapped") or row.get("href") or "").strip()


def _worth_opening_organic_row(score: int, row: dict) -> bool:
    """
    Opening a SERP row costs ~5–15s (navigation + settle + go_back).

    Skip zehitomo.com category/SEO pages (not /profile/) and zero-score junk.
    """
    href = str(row.get("href") or "").strip().lower()
    dest = _row_dest_url(row).lower()
    if "zehitomo.com/profile/" in dest or "zehitomo.com/profile/" in href:
        return True
    if "zehitomo.com" in dest and "/profile/" not in dest:
        return False
    if score <= 0:
        return False
    if any(
        bad in dest
        for bad in (
            "facebook.com",
            "yahoo.co.jp",
            "you15151.com",
            "amazingtalker.com",
            "chiebukuro",
        )
    ):
        return False
    title = str(row.get("title") or "")
    title_l = title.lower()
    if any(
        bad in title_l
        for bad in (
            "facebook.com",
            "webike",
            "x.com",
            "twitter",
            "chiebukuro",
            "tosh-tec",
        )
    ):
        return False
    if "バイク用品" in title:
        return False
    # Google /goto hides the URL — open only if title looks like a Zehitomo pro card.
    if "/goto" in href or href.startswith("/goto"):
        if "zehitomo" in title_l or "ゼヒトモ" in title:
            return True
        # "| 東京都…" alone is not enough (TOSH-TEC uses "| バイク用品…").
        return False
    return score >= 10


def _default_max_queries(name: str) -> int:
    """Enough variants to reach ``site:zehitomo.com/profile`` for longer names."""
    return 3


def _open_ranked_serp_results_sync(
    page,
    name: str,
    serp: dict[str, Any],
    *,
    search_url_fallback: str = "",
) -> dict[str, Any]:
    from app.services.urls import canonicalize_zehitomo_profile_url

    picked = pick_zehitomo_profile_from_serp(serp, name)
    if picked.get("url") and name_matches_text(
        name, picked.get("title") or "", picked.get("url") or ""
    ):
        return {**picked, "opened": []}

    results = [r for r in (serp.get("results") or []) if isinstance(r, dict)]
    ranked: list[tuple[int, int, dict]] = []
    for idx, row in enumerate(results):
        title = str(row.get("title") or "")
        href = str(row.get("href") or "")
        if is_noise_serp_title(title):
            continue
        ranked.append((score_serp_candidate(name, title, href), idx, row))
    ranked.sort(key=lambda x: (-x[0], x[1]))

    bare = strip_san_for_search(name)
    limit = 2
    opened: list[dict[str, Any]] = []

    open_candidates = [
        (score, row)
        for score, _idx, row in ranked
        if _worth_opening_organic_row(score, row)
    ][:limit]

    if not open_candidates and ranked:
        print(
            "[profile-url] no promising SERP links to open "
            "(skipping slow category/SEO pages)"
        )

    for rank_i, (score, row) in enumerate(open_candidates, start=1):
        href = str(row.get("href") or "").strip()
        title = str(row.get("title") or "")
        if not (
            href.startswith("http")
            or href.startswith("/url")
            or href.startswith("/goto")
        ):
            continue
        print(f"[profile-url] open #{rank_i} (score={score}): {title!r}")
        try:
            _pw_goto_sync(page, href, settle_s=1.2)
        except Exception as e:
            opened.append(
                {
                    "rank": rank_i,
                    "title": title,
                    "href": href,
                    "ok": False,
                    "reason": f"goto_failed:{type(e).__name__}",
                }
            )
            if search_url_fallback:
                try:
                    _pw_goto_sync(page, search_url_fallback, settle_s=1.5)
                except Exception:
                    pass
            continue

        final = _pw_current_url(page)
        matched = canonicalize_zehitomo_profile_url(final)
        name_ok = bool(matched) and name_matches_text(name, title, matched, final)
        opened.append(
            {
                "rank": rank_i,
                "title": title,
                "href": href,
                "final": final,
                "matched": matched,
                "name_ok": name_ok,
            }
        )
        print(
            f"[profile-url] #{rank_i} final={final!r} "
            f"matched={matched or '(no)'} name_ok={name_ok}"
        )
        if matched and name_ok:
            return {
                "url": matched,
                "how": f"opened_organic_{rank_i}",
                "title": title,
                "href": href,
                "opened": opened,
                "serp_ok": bool(serp.get("serp_ok")),
                "blocked": bool(serp.get("blocked")),
            }
        if search_url_fallback:
            # go_back from Facebook/X often hangs until timeout — jump to SERP URL.
            try:
                _pw_goto_sync(page, search_url_fallback, settle_s=1.0)
            except Exception:
                pass
        else:
            try:
                page.go_back(wait_until="domcontentloaded", timeout=8_000)
                time.sleep(0.4)
            except Exception:
                pass

    if picked.get("url"):
        return {**picked, "opened": opened, "how": picked.get("how") or "serp_profile"}

    return {
        "url": "",
        "how": "",
        "title": "",
        "href": "",
        "opened": opened,
        "serp_ok": bool(serp.get("serp_ok")),
        "blocked": bool(serp.get("blocked")),
    }


def lookup_zehitomo_profile_url_sync(
    page,
    contractor_name: str,
    *,
    max_queries: int | None = None,
    wait_captcha: bool = False,
) -> dict[str, Any]:
    """Playwright-sync — same loop as ``google_search_test.lookup_zehitomo_profile_url``."""
    name = (contractor_name or "").strip()
    empty: dict[str, Any] = {
        "url": "",
        "how": "",
        "query": "",
        "queries": [],
        "opened": [],
        "blocked": False,
        "serp_ok": False,
    }
    if not name:
        return empty

    limit = max_queries if max_queries is not None else _default_max_queries(name)
    queries = google_profile_search_queries(name)[: max(1, limit)]
    last = dict(empty)

    for qi, query in enumerate(queries):
        if qi > 0:
            print(
                f"[profile-url] pause {GOOGLE_BETWEEN_QUERIES_S}s before next query…"
            )
            time.sleep(GOOGLE_BETWEEN_QUERIES_S)

        serp = google_search_like_human_sync(page, query, wait_captcha=wait_captcha)
        print(
            f"[profile-url] SERP count={serp.get('count')} "
            f"profiles={len(serp.get('profiles') or [])} "
            f"serp_ok={serp.get('serp_ok')} blocked={serp.get('blocked')}"
        )

        if is_google_blocked(serp):
            print(
                f"[profile-url] Google bot-check /sorry — skip remaining queries. "
                f"url={serp.get('url')}"
            )
            last = {
                **empty,
                "blocked": True,
                "query": query,
                "queries": (last.get("queries") or []) + [query],
                "serp_ok": False,
            }
            if not wait_captcha:
                return last
            continue

        found = _open_ranked_serp_results_sync(
            page,
            name,
            serp,
            search_url_fallback=google_search_url(query, basic_html=False),
        )
        last = {
            **found,
            "query": query,
            "queries": (last.get("queries") or []) + [query],
        }
        if found.get("url"):
            return last

    return last


def find_url_to_access_to_contractor_sync(
    page,
    contractor_name: str,
    return_url: str,
    *,
    max_queries: int | None = None,
    navigate_back: bool = True,
    wait_captcha: bool = False,
) -> dict[str, Any]:
    """
    Google search → profile URL → optionally navigate back to ``return_url``.

    Set ``navigate_back=False`` when Google runs in a separate Chrome tab
    (Zehitomo stays open in Camoufox).
    """
    name = (contractor_name or "").strip()
    if not name:
        return {
            "contractor_name": "",
            "url_to_access_to_contractor": "",
            "search_query": "",
            "queries_tried": [],
            "how": "",
            "google_blocked": False,
        }

    result = lookup_zehitomo_profile_url_sync(
        page, name, max_queries=max_queries, wait_captcha=wait_captcha
    )
    profile_url = result.get("url") or ""
    if result.get("blocked") and not profile_url:
        print("[profile-url] Google /sorry — leaving profile URL blank and continuing")
    query = result.get("query") or f"{name} ゼヒトモ"

    if navigate_back and return_url:
        try:
            time.sleep(1.0)
            _pw_goto_sync(page, return_url, settle_s=1.5)
        except Exception:
            pass

    print(
        f"[profile-url] done query={query!r} → {profile_url or '(none)'} "
        f"how={result.get('how')!r} blocked={result.get('blocked')}"
    )
    return {
        "contractor_name": name,
        "search_query": query,
        "queries_tried": result.get("queries") or [],
        "how": result.get("how") or "",
        "opened_results": result.get("opened") or [],
        "google_blocked": bool(result.get("blocked")),
        "url_to_access_to_contractor": profile_url,
    }
