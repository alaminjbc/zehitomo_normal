"""Form → gates → contractor list → probe (production scrape, no locator docs)."""

from __future__ import annotations

import re
from typing import Any

from app.config import BASE_URL
from app.models import Contractor, ScrapingResult

REQUEST_URL_RE = re.compile(
    r"(https://www\.zehitomo\.com/request/[a-f0-9]+)",
    re.I,
)


class CaptchaDetected(RuntimeError):
    """Postal / Cloudflare captcha — rotation scripts use exit code 2."""


def _log_postal_captcha(reason: str) -> None:
    print(f"[CAPTCHA] postal/Cloudflare detected — {reason}")


class CombinationFlowError(RuntimeError):
    pass


def camoufox_profile_arg(name: str) -> str:
    """``tasnia1_camoufox`` → ``tasnia1`` for ``camoufox_persistent``."""
    if name.endswith("_camoufox"):
        return name[: -len("_camoufox")]
    return name


def normalize_request_url(page) -> str:
    url = (page.url or "").strip()
    m = REQUEST_URL_RE.search(url)
    if m:
        return m.group(1)
    if "/request/" in url:
        return url.split("/apply/")[0].split("?")[0]
    return url


def run_combination_flow(
    page,
    *,
    service_url: str,
    answers: list[str],
    gate_wait: int = 60,
    list_wait: int = 0,
    interactive_login: bool = True,
) -> str:
    from hardcoded.discover_locators import (
        _is_postal,
        captcha_blocks_scrape,
        close_request_modal_if_open,
        dismiss_request_onboarding,
        ensure_form_surface,
        fill_combination_unordered,
        fill_postal,
        is_cloudflare_block,
        login_gate_visible,
        postal_challenge_blocks_progress,
        pause_for_login_gate,
        snapshot_safe,
        try_post_gates,
        wait_and_observe_post_gate,
    )
    from hardcoded.explore_contractors import dismiss_overlays

    page.goto(service_url, wait_until="domcontentloaded", timeout=90_000)
    try:
        page.wait_for_load_state("networkidle", timeout=30_000)
    except Exception:
        page.wait_for_timeout(2000)
    snap = snapshot_safe(page)
    if is_cloudflare_block(snap):
        _log_postal_captcha("blocked on service page load")
        raise CaptchaDetected("Cloudflare block on service page")

    close_request_modal_if_open(page)
    page.wait_for_timeout(500)

    try:
        fill_combination_unordered(page, answers)
    except RuntimeError as e:
        raise CombinationFlowError(f"Form fill failed: {e}") from e

    postal_values = [a for a in answers if _is_postal(a)]
    if not postal_values:
        raise CombinationFlowError("No postal code in combination answers")

    request_url = ""
    for select in postal_values:
        ensure_form_surface(page)
        snap_before = snapshot_safe(page)
        if captcha_blocks_scrape(snap_before):
            _log_postal_captcha("before postal submit")
            raise CaptchaDetected("Captcha before postal submit")

        outcome = fill_postal(page, select, answers)
        page.wait_for_timeout(1500)
        snap_after = snapshot_safe(page)
        if outcome == "captcha" or captcha_blocks_scrape(snap_after):
            _log_postal_captcha("after postal submit")
            raise CaptchaDetected("Captcha after postal submit")
        if outcome == "timeout" and postal_challenge_blocks_progress(
            snap_after, service_url
        ):
            _log_postal_captcha("postal submit timed out on service page")
            raise CaptchaDetected("Postal submit timed out on service page (captcha)")

        if outcome not in ("request_url", "apply_list"):
            try_post_gates(page)
            snap_gates = snapshot_safe(page)
            if postal_challenge_blocks_progress(snap_gates, service_url):
                _log_postal_captcha("blocked after post-form gates")
                raise CaptchaDetected("Postal flow blocked after gates (captcha)")

        if login_gate_visible(page):
            if interactive_login:
                pause_for_login_gate(page)
            else:
                raise CombinationFlowError(
                    "Login gate (LINE/email) — complete login in Camoufox and retry"
                )

        observe = wait_and_observe_post_gate(page, gate_wait)
        if observe.get("captcha"):
            _log_postal_captcha("during post-gate wait")
            raise CaptchaDetected("Captcha during gate wait (postal Cloudflare)")
        final = observe.get("final_snap") or {}
        if captcha_blocks_scrape(final):
            _log_postal_captcha("after gate wait")
            raise CaptchaDetected("Captcha after gate wait")

        flags = (final.get("flags") or {}) if isinstance(final, dict) else {}
        if list_wait > 0:
            page.wait_for_timeout(list_wait * 1000)

        if not flags.get("hasApplyList"):
            if postal_challenge_blocks_progress(final, service_url):
                _log_postal_captcha(
                    "stuck on service page — no contractor list "
                    f"(url={final.get('url', page.url)!r})"
                )
                raise CaptchaDetected(
                    "Postal/service page blocked — no contractor list "
                    f"(url={final.get('url', page.url)!r})"
                )
            raise CombinationFlowError(
                "Contractor list did not appear after gate wait "
                f"(url={final.get('url', page.url)!r})"
            )

        dismiss_request_onboarding(page)
        dismiss_overlays(page)
        request_url = normalize_request_url(page)
        break

    if not request_url or "/request/" not in request_url:
        raise CombinationFlowError(f"Not on request page: {page.url!r}")
    return request_url


def rows_to_contractors(rows: list[dict[str, Any]]) -> list[Contractor]:
    out: list[Contractor] = []
    for row in rows:
        out.append(
            Contractor(
                contractor_name=str(row.get("contractor_name") or ""),
                location=str(row.get("location") or ""),
                phone_number=str(row.get("phone_number") or ""),
                email=str(row.get("email") or ""),
                url_to_access_to_contractor=str(
                    row.get("url_to_access_to_contractor") or ""
                ),
                other_contractor_website_url=str(
                    row.get("other_website_url") or ""
                ),
            )
        )
    return out


def _probe_contractors(
    page,
    request_url: str,
    *,
    google_chrome: bool,
    chrome_profile: str,
    google_pause_seconds: float,
) -> list[dict[str, Any]]:
    from hardcoded.explore_contractors import google_chrome_page, probe_all_contractors

    def run_probe(google_page) -> list[dict[str, Any]]:
        return probe_all_contractors(
            page,
            request_url,
            None,
            google_profile=True,
            google_page=google_page,
            google_wait_captcha=False,
            google_pause_seconds=google_pause_seconds,
        )

    if google_chrome:
        with google_chrome_page(chrome_profile, True) as gpage:
            return run_probe(gpage)
    return run_probe(None)


def scrape_combination_chrome(
    profile: str,
    *,
    service_name: str,
    service_url: str,
    combination_id: str,
    combo: dict[str, Any],
    gate_wait: int = 60,
    list_wait: int = 0,
    google_pause_seconds: float = 25.0,
    interactive_login: bool = True,
) -> ScrapingResult:
    """One Chrome profile for form + contractors + Google (same as agent scraper)."""
    from playwright.sync_api import sync_playwright

    from app.services.browser import clear_stale_profile_locks, profile_path
    from app.services.options import answers_from_steps
    from hardcoded.discover_locators import launch_context
    from hardcoded.explore_contractors import probe_all_contractors

    base = camoufox_profile_arg(profile)
    prof = profile_path(base)
    if not prof.is_dir():
        raise FileNotFoundError(
            f"Chrome profile missing: {prof}\n"
            f"Run: python login_profile.py {base}"
        )

    if not service_url.startswith("http"):
        service_url = BASE_URL + (
            service_url if service_url.startswith("/") else "/" + service_url
        )

    answers = answers_from_steps(combo.get("steps") or [])
    postal = str(combo.get("postal_code") or "")
    clear_stale_profile_locks(prof)
    rows: list[dict[str, Any]] = []

    print(f"Chrome profile (Zehitomo + Google): {prof.resolve()}")
    with sync_playwright() as playwright:
        ctx = launch_context(playwright, prof, headless=False, proxy_args=None)
        page = ctx.new_page()
        try:
            request_url = run_combination_flow(
                page,
                service_url=service_url,
                answers=answers,
                gate_wait=gate_wait,
                list_wait=list_wait,
                interactive_login=interactive_login,
            )
            print(f"Request URL: {request_url}")
            rows = probe_all_contractors(
                page,
                request_url,
                None,
                google_profile=True,
                google_page=None,
                google_wait_captcha=False,
                google_pause_seconds=google_pause_seconds,
            )
        finally:
            try:
                page.close()
            except Exception:
                pass
            try:
                ctx.close()
            except Exception:
                pass

    return ScrapingResult(
        postal_code=postal,
        service=service_name,
        combination_id=combination_id,
        contractors=rows_to_contractors(rows),
    )


def scrape_combination_camoufox(
    profile: str,
    *,
    service_name: str,
    service_url: str,
    combination_id: str,
    combo: dict[str, Any],
    gate_wait: int = 60,
    list_wait: int = 0,
    google_wait_captcha: bool = False,
    google_pause_seconds: float = 25.0,
    google_chrome: bool = False,
    interactive_login: bool = True,
) -> ScrapingResult:
    from app.services.options import answers_from_steps

    from hardcoded.camoufox import camoufox_persistent, camoufox_profile_path

    prof = camoufox_profile_path(profile)
    if not prof.is_dir():
        raise FileNotFoundError(
            f"Camoufox profile missing: {prof}\n"
            f"Run: python hardcoded/login_camoufox.py {camoufox_profile_arg(profile)}"
        )

    if not service_url.startswith("http"):
        service_url = BASE_URL + (
            service_url if service_url.startswith("/") else "/" + service_url
        )

    answers = answers_from_steps(combo.get("steps") or [])
    postal = str(combo.get("postal_code") or "")

    chrome_profile = camoufox_profile_arg(profile)
    rows: list[dict[str, Any]] = []

    with camoufox_persistent(
        camoufox_profile_arg(profile), headless=False
    ) as (ctx, _restored):
        page = ctx.new_page()
        try:
            request_url = run_combination_flow(
                page,
                service_url=service_url,
                answers=answers,
                gate_wait=gate_wait,
                list_wait=list_wait,
                interactive_login=interactive_login,
            )
            print(f"Request URL: {request_url}")
            print(
                "[pipeline] contractor probe phase "
                f"(google_chrome={google_chrome}, profile={chrome_profile})",
                flush=True,
            )
            rows = _probe_contractors(
                page,
                request_url,
                google_chrome=google_chrome,
                chrome_profile=chrome_profile,
                google_pause_seconds=google_pause_seconds,
            )
        finally:
            try:
                page.close()
            except Exception:
                pass

    return ScrapingResult(
        postal_code=postal,
        service=service_name,
        combination_id=combination_id,
        contractors=rows_to_contractors(rows),
    )