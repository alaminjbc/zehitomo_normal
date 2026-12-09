"""
Walk one options.json combination with Playwright + saved Chrome profile.
Snapshot DOM (selectors, data-test-id, roles) into docs/locators/*.md for
hardcoded scraper design.

Usage (repo root):
    python hardcoded/discover_locators.py
    python hardcoded/discover_locators.py --profile hasan1 --combination combination1
    python hardcoded/discover_locators.py --no-contractors   # form only
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import BASE_URL  # noqa: E402
from app.services.browser import (  # noqa: E402
    CHAT_CONTENT_JS,
    JAPAN_CHROME_ARGS,
    ChromeCdpHandle,
    clear_stale_profile_locks,
    find_google_chrome,
    linux_chrome_args,
    profile_path,
    set_japan_chrome_language,
    start_chrome_cdp,
    stop_chrome_cdp,
    wait_chrome_cdp,
)
from app.services.options import (  # noqa: E402
    answers_from_steps,
    list_combinations,
    load_options,
)

# Shared with combination_creation/backup_file/zehitomo_combination.py
CTA_SEL = "button[class*='RequestFormCTA_button']"
MODAL_SEL = "[data-test-id='request-form-modal']"
ENTRY_TITLE_SEL = "[class*='RequestFormEntry_title']"
ENTRY_BUTTON_TEXT_SEL = "[class*='form-entry-button-text']"
PAGE_ENTRY_SEL = "[class*='HomeRequestFormEntry_container']"
ADDRESS_INPUT_SEL = "#map-search-box-search-input"
NEXT_SEL = "button[data-test-id^='request-next']"
BACK_SEL = "button:has-text('戻る')"
WIZARD_FORM_SEL = "[data-test-id='request-form']"
WIZARD_VISIBLE_STEP_SEL = (
    f"{WIZARD_FORM_SEL} > div[id]:not([class*='Wizard_hide']):not([class*='hide'])"
)
WIZARD_HEADER_SEL = "[class*='NewRequestFormHeader_title']"
RADIO_LABEL_SEL = "[class*='RadioFieldRenderer_label']"
RADIO_LABEL_CONTAINER_SEL = "label[class*='Radio_container']"
HERO_ENTRY_BUTTON_SEL = "button[class*='HomeRequestFormEntry_form-entry-button']"
JUMBOTRON_SEL = "[data-test-id='jumbotron']"
FORM_ROOT_SELECTORS = (MODAL_SEL, PAGE_ENTRY_SEL, JUMBOTRON_SEL)

DOCS_DIR = ROOT / "docs" / "locators"
SCREEN_DIR = DOCS_DIR / "screenshots"

SNAPSHOT_JS = """
(limit) => {
  const max = limit || 80;
  const items = [];
  const seen = new Set();

  const shortClass = (el) => {
    const c = el.className;
    if (typeof c !== 'string') return '';
    return c.split(/\\s+/).filter(Boolean).slice(0, 4).join(' ');
  };

  const cssPath = (el) => {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return '#' + CSS.escape(el.id);
    const tid = el.getAttribute('data-test-id');
    if (tid) return `[data-test-id="${tid}"]`;
    const tag = el.tagName.toLowerCase();
    const cls = shortClass(el);
    if (cls) return `${tag}.${cls.split(' ').join('.')}`;
    return tag;
  };

  const pick = (el) => {
    if (!el || el.nodeType !== 1) return null;
    const key = cssPath(el) + '|' + (el.innerText || '').slice(0, 40);
    if (seen.has(key)) return null;
    seen.add(key);
    const rect = el.getBoundingClientRect();
    const visible = rect.width > 0 && rect.height > 0;
    const text = (el.innerText || el.textContent || '').trim().replace(/\\s+/g, ' ');
    return {
      tag: el.tagName.toLowerCase(),
      id: el.id || '',
      dataTestId: el.getAttribute('data-test-id') || '',
      role: el.getAttribute('role') || '',
      type: el.getAttribute('type') || '',
      name: el.getAttribute('name') || '',
      href: el.href || el.getAttribute('href') || '',
      classes: shortClass(el),
      text: text.slice(0, 120),
      visible,
      cssHint: cssPath(el),
      playwrightHints: [
        el.id ? `#${el.id}` : '',
        el.getAttribute('data-test-id')
          ? `[data-test-id="${el.getAttribute('data-test-id')}"]`
          : '',
        text && text.length < 40 ? `${el.tagName.toLowerCase()}:has-text("${text.slice(0, 30)}")` : '',
      ].filter(Boolean),
    };
  };

  const selectors = [
    '[data-test-id]',
    'button',
    'a[href]',
    'input',
    'textarea',
    'label',
    '[class*="RequestForm"]',
    '[class*="HomeRequestForm"]',
    '[class*="Chat"]',
    '[class*="chat"]',
    '[class*="Contractor"]',
    '[class*="contractor"]',
    '[class*="Message"]',
    '[class*="message"]',
    'h1', 'h2', 'h3',
  ];

  for (const sel of selectors) {
    for (const el of document.querySelectorAll(sel)) {
      const row = pick(el);
      if (row) items.push(row);
      if (items.length >= max) break;
    }
    if (items.length >= max) break;
  }

  const bodyText = ((document.body && document.body.innerText) || '').slice(0, 2500);
  const turnstileSel =
    'iframe[src*="challenges.cloudflare.com"], iframe[src*="turnstile"], ' +
    '#cf-turnstile, [class*="turnstile"], [id*="turnstile"]';
  const flags = {
    hasModal: !!document.querySelector('[data-test-id="request-form-modal"]'),
    hasPageEntry: !!document.querySelector('[class*="HomeRequestFormEntry_container"]'),
    hasAddress: !!document.querySelector('#map-search-box-search-input'),
    hasTurnstile: !!document.querySelector(turnstileSel),
    hasCaptchaText: /captcha|cloudflare|ロボット|unusual traffic|verify you are human|人間であることを確認/i.test(bodyText),
    hasLoginGate: /LINE|メールアドレス|パスワード|padlock/i.test(bodyText) && /ログイン|認証/.test(bodyText),
    hasNewRequest: /新しく依頼を出す/.test((document.documentElement.innerText || '')),
    hasPrevRequest: /前回の依頼を確認する/.test((document.documentElement.innerText || '')),
    hasProMiru: bodyText.includes('プロを見る'),
    hasApplyList: !!document.querySelector('[data-test-id="apply-list"]'),
    hasDuplicateRequest: /すでに同じカテゴリーで依頼/.test(
      (document.documentElement.innerText || '')
    ),
  };

  return {
    url: location.href,
    title: document.title || '',
    flags,
    elementCount: items.length,
    elements: items,
    bodyPreview: bodyText.slice(0, 800),
  };
}
"""


def _normalize(s: str) -> str:
    return " ".join((s or "").split())


def _is_postal(select: str) -> bool:
    return bool(re.match(r"^\d{3}-\d{4}$", str(select).strip()))


def _slug(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^\w\u3040-\u30ff\u4e00-\u9fff-]+", "_", text.strip())[:max_len]
    return s or "step"


def launch_context(playwright, profile: Path, headless: bool, proxy_args: list[str] | None):
    chrome = find_google_chrome()
    if chrome is None:
        raise FileNotFoundError("Google Chrome not found")
    removed = clear_stale_profile_locks(profile)
    if removed:
        print("Cleared locks:", ", ".join(removed))
    set_japan_chrome_language(profile)
    args = [
        "--disable-blink-features=AutomationControlled",
        *linux_chrome_args(),
        *JAPAN_CHROME_ARGS,
    ]
    if proxy_args:
        args.extend(proxy_args)
    return playwright.chromium.launch_persistent_context(
        str(profile),
        channel="chrome",
        headless=headless,
        viewport={"width": 1440, "height": 900},
        args=args,
        ignore_default_args=["--enable-automation"],
    )


def snapshot(page, limit: int = 80) -> dict:
    return page.evaluate(SNAPSHOT_JS, limit)


def snapshot_safe(page, limit: int = 80, retries: int = 4) -> dict:
    """``snapshot`` with retries when navigation races ``page.evaluate``."""
    last_err: BaseException | None = None
    for attempt in range(retries):
        try:
            page.wait_for_load_state("domcontentloaded", timeout=20_000)
        except Exception:
            pass
        try:
            return page.evaluate(SNAPSHOT_JS, limit)
        except Exception as e:
            last_err = e
            msg = str(e).lower()
            if "destroyed" in msg or "navigation" in msg or "context" in msg:
                page.wait_for_timeout(400 * (attempt + 1))
                continue
            raise
    if last_err is not None:
        raise last_err
    return snapshot(page, limit)


def md_snapshot(phase: str, data: dict) -> str:
    lines = [
        f"# {phase}",
        "",
        f"- **URL:** `{data.get('url', '')}`",
        f"- **Title:** {data.get('title', '')}",
        "",
        "## Page flags",
        "",
    ]
    flags = data.get("flags") or {}
    for k, v in flags.items():
        lines.append(f"- `{k}`: {v}")
    lines.extend(["", "## Body preview", "", "```", (data.get("bodyPreview") or "")[:800], "```", ""])
    lines.extend(["## Elements (sample)", "", "| visible | tag | data-test-id | text | playwright hints |", "|---|---|---|---|---|"])
    for el in data.get("elements") or []:
        hints = ", ".join((el.get("playwrightHints") or [])[:2])
        lines.append(
            f"| {el.get('visible')} | `{el.get('tag')}` | `{el.get('dataTestId')}` | "
            f"{(el.get('text') or '')[:50].replace('|', '/')} | `{hints}` |"
        )
    lines.append("")
    return "\n".join(lines)


def is_cloudflare_block(snap: dict) -> bool:
    """Postal / gate Cloudflare Turnstile or challenge pages (agent report_captcha)."""
    flags = snap.get("flags") or {}
    if flags.get("hasApplyList"):
        return False
    if flags.get("hasTurnstile"):
        return True
    title = (snap.get("title") or "").lower()
    if "attention required" in title or "cloudflare" in title:
        return True
    if flags.get("hasCaptchaText"):
        body = (snap.get("bodyPreview") or "").lower()
        if any(
            token in body
            for token in (
                "blocked",
                "cloudflare",
                "verify",
                "しばらく",
                "ロボット",
                "unusual traffic",
            )
        ):
            return True
        # Turnstile overlay: little visible text but flag matched
        return True
    return False


def postal_challenge_blocks_progress(snap: dict, service_url: str) -> bool:
    """
    Still on the service/form surface after postal — treat as postal captcha for rotate.

    Matches “stuck on air-conditioner-cleaner” with address/modal/Turnstile and no request page.
    """
    if captcha_blocks_scrape(snap):
        return True
    flags = snap.get("flags") or {}
    if flags.get("hasApplyList"):
        return False
    url = (snap.get("url") or "").lower()
    if "/request/" in url:
        return False
    path = service_url.split("zehitomo.com")[-1].strip("/").lower()
    tail = path.split("/")[-1] if path else ""
    on_service = bool(tail and tail in url)
    if not on_service:
        return False
    if flags.get("hasTurnstile"):
        return True
    # Address step or wizard still open on service URL → postal never completed
    if flags.get("hasAddress") or flags.get("hasModal"):
        return True
    return False


def iter_form_roots(page):
    for sel in FORM_ROOT_SELECTORS:
        loc = page.locator(sel)
        if not loc.count():
            continue
        try:
            if loc.first.is_visible():
                yield loc.first
        except Exception:
            continue


def close_request_modal_if_open(page) -> bool:
    """Dismiss a leftover request modal (stale session / wrong step)."""
    modal = page.locator(MODAL_SEL)
    try:
        if not modal.count() or not modal.first.is_visible():
            return False
    except Exception:
        return False
    for sel in (
        "[data-test-id='request-form-modal'] button[class*='Close']",
        "[data-test-id='request-form-modal'] button[class*='close']",
    ):
        btn = page.locator(sel)
        if btn.count():
            try:
                btn.first.click(timeout=2000)
                page.wait_for_timeout(500)
                if not modal.first.is_visible():
                    return True
            except Exception:
                continue
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(600)
        return not modal.first.is_visible()
    except Exception:
        return False


def wizard_root(page):
    """Visible wizard form inside the request modal (or standalone)."""
    modal = page.locator(MODAL_SEL)
    if modal.count():
        try:
            if modal.first.is_visible():
                inner = modal.first.locator(WIZARD_FORM_SEL)
                if inner.count():
                    return inner.first
                return modal.first
        except Exception:
            pass
    form = page.locator(WIZARD_FORM_SEL)
    if form.count():
        try:
            if form.first.is_visible():
                return form.first
        except Exception:
            pass
    return None


def iter_visible_wizard_steps(page):
    root = wizard_root(page)
    if root is None:
        return
    steps = root.locator("div[id]:not([class*='Wizard_hide']):not([class*='hide'])")
    for i in range(steps.count()):
        step = steps.nth(i)
        try:
            if step.is_visible():
                yield step
        except Exception:
            continue


def click_custom_radio_label(page, label) -> None:
    """Zehitomo hides native radio inputs; click the visible label."""
    label.scroll_into_view_if_needed()
    try:
        label.click(timeout=8000)
    except Exception:
        label.click(force=True)
    page.wait_for_timeout(400)


def wait_for_wizard(page, timeout: int = 25_000) -> None:
    page.wait_for_selector(
        f"{MODAL_SEL}, {WIZARD_FORM_SEL}",
        state="visible",
        timeout=timeout,
    )
    page.wait_for_timeout(500)


def current_wizard_heading(page) -> str:
    root = wizard_root(page)
    if root is None:
        return ""
    for sel in (WIZARD_HEADER_SEL, ENTRY_TITLE_SEL, "h2", "h3"):
        loc = root.locator(sel)
        if not loc.count():
            continue
        for i in range(loc.count()):
            h = loc.nth(i)
            try:
                if not h.is_visible():
                    continue
            except Exception:
                continue
            text = _normalize(h.inner_text())
            if text:
                return text
    return ""


def current_modal_heading(page) -> str:
    heading = current_wizard_heading(page)
    if heading:
        return heading
    modal = page.locator(MODAL_SEL)
    if not modal.count():
        return ""
    try:
        if not modal.first.is_visible():
            return ""
    except Exception:
        return ""
    for sel in (ENTRY_TITLE_SEL, "h2", "h3"):
        loc = modal.first.locator(sel)
        if loc.count():
            text = _normalize(loc.first.inner_text())
            if text:
                return text
    return ""


def option_visible(page, option: str) -> bool:
    want = _normalize(option)
    for step in iter_visible_wizard_steps(page):
        for label_p in step.locator(RADIO_LABEL_SEL).all():
            try:
                if label_p.is_visible() and labels_match(want, label_p.inner_text()):
                    return True
            except Exception:
                continue
        for label in step.locator(RADIO_LABEL_CONTAINER_SEL).all():
            try:
                if label.is_visible() and labels_match(want, label.inner_text()):
                    return True
            except Exception:
                continue
    container = page.locator(PAGE_ENTRY_SEL)
    if container.count():
        try:
            if container.first.is_visible():
                root = container.first
                for text in root.locator(ENTRY_BUTTON_TEXT_SEL).all():
                    if labels_match(want, text.inner_text()):
                        return True
        except Exception:
            pass
    return False


def click_back(page) -> bool:
    roots: list = []
    root = active_form_root(page)
    if root is not None:
        roots.append(root)
    roots.append(page)
    for scope in roots:
        loc = scope.locator(BACK_SEL) if scope != page else page.locator(BACK_SEL)
        if not loc.count():
            continue
        btn = loc.last
        try:
            if btn.is_visible() and not btn.is_disabled():
                btn.click()
                page.wait_for_timeout(800)
                return True
        except Exception:
            continue
    return False


def rewind_until_option(page, option: str, max_back: int = 20) -> None:
    """Hero banner clicks can resume a draft mid-form — go back to the expected step."""
    if option_visible(page, option):
        return
    for _ in range(max_back):
        if option_visible(page, option):
            return
        if not click_back(page):
            break
        page.wait_for_timeout(500)


def click_next_modal(page) -> bool:
    """Click the modal's 次へ once (must be enabled)."""
    modal = page.locator(MODAL_SEL)
    if not modal.count():
        return click_next(page)
    try:
        if not modal.first.is_visible():
            return click_next(page)
    except Exception:
        return click_next(page)
    nxt = modal.first.locator(NEXT_SEL).last
    if not nxt.count():
        return False
    try:
        nxt.wait_for(state="visible", timeout=8000)
        if nxt.is_disabled():
            return False
        nxt.click()
        page.wait_for_timeout(900)
        return True
    except Exception:
        return False


MODAL_SECTIONS_JS = """
() => {
  const modal = document.querySelector('[data-test-id="request-form-modal"]');
  if (!modal) return [];
  const titleSel = "[class*='RequestFormEntry_title']";
  const titles = [...modal.querySelectorAll(titleSel)];
  const sections = [];
  for (let i = 0; i < titles.length; i++) {
    const heading = (titles[i].innerText || '').trim().replace(/\\s+/g, ' ');
    const options = [];
    let answered = false;
    for (const r of modal.querySelectorAll("input[type='radio']")) {
      let label = r.closest('label');
      if (!label && r.id) {
        label = modal.querySelector(`label[for="${r.id}"]`);
      }
      if (!label) continue;
      const follows =
        Boolean(titles[i].compareDocumentPosition(label) & Node.DOCUMENT_POSITION_FOLLOWING);
      if (!follows) continue;
      if (titles[i + 1]) {
        const beforeNext = Boolean(
          titles[i + 1].compareDocumentPosition(label) & Node.DOCUMENT_POSITION_FOLLOWING
        );
        if (beforeNext) continue;
      }
      const text = (label.innerText || '').trim().replace(/\\s+/g, ' ');
      if (text) options.push(text);
      if (r.checked) answered = true;
    }
    sections.push({ heading, options, answered });
  }
  return sections;
}
"""


def modal_question_sections(page) -> list[dict]:
    data = page.evaluate(MODAL_SECTIONS_JS)
    return data if isinstance(data, list) else []


def _pick_for_section_options(
    options: list[str],
    combination_selects: list[str],
) -> tuple[str, str]:
    for opt in options:
        for combo in combination_selects:
            if labels_match(combo, opt):
                return opt, "combo"
    return options[0], "any"


def fill_remaining_labels_on_scroll(
    page,
    combination_selects: list[str],
) -> list[str]:
    """
    Multi-label modal step: scroll to each title block, answer unanswered sections.

    Sheet match when possible; otherwise first option on that label (2nd label rule).
    """
    modal = page.locator(MODAL_SEL).first
    titles = modal.locator(ENTRY_TITLE_SEL)
    count = titles.count()
    picked: list[str] = []

    for i in range(count):
        title = titles.nth(i)
        title.scroll_into_view_if_needed()
        page.wait_for_timeout(500)

        sections = modal_question_sections(page)
        if i >= len(sections):
            continue
        sec = sections[i]
        if sec.get("answered"):
            continue
        options = list(sec.get("options") or [])
        if not options:
            lab = title.locator("xpath=following::label[input[@type='radio']][1]")
            if lab.count():
                try:
                    lab.first.scroll_into_view_if_needed()
                    text = _normalize(lab.first.inner_text()) or "(first-radio)"
                    lab.first.click()
                    try:
                        lab.first.locator("input[type='radio']").first.check(force=True)
                    except Exception:
                        pass
                    print(f"  [fill-any] (scroll) {sec.get('heading', '?')[:50]} → {text!r}")
                    picked.append(text)
                except Exception as exc:
                    print(f"  [fill] xpath radio skip: {exc}")
            continue

        choice, tag = _pick_for_section_options(options, combination_selects)
        heading = (sec.get("heading") or "?")[:50]
        print(f"  [fill-{tag}] (scroll) {heading} → {choice!r}")
        try:
            click_option_in_modal(page, choice)
            picked.append(choice)
        except RuntimeError as exc:
            print(f"  [fill] skip {heading!r}: {exc}")

    try:
        nxt = modal.locator(NEXT_SEL).last
        nxt.scroll_into_view_if_needed()
        page.wait_for_timeout(300)
    except Exception:
        pass
    return picked


def complete_multi_label_screen_and_next(
    page,
    combination_selects: list[str],
) -> bool:
    """Fill scrolled secondary labels, then click 次へ when every section is answered."""
    sections = modal_question_sections(page)
    if len(sections) <= 1:
        return False

    fill_remaining_labels_on_scroll(page, combination_selects)
    sections = modal_question_sections(page)
    if not all(
        s.get("answered") or not (s.get("options") or [])
        for s in sections
    ):
        fill_remaining_labels_on_scroll(page, combination_selects)
        sections = modal_question_sections(page)

    if not all(
        s.get("answered") or not (s.get("options") or [])
        for s in sections
    ):
        return False

    modal = page.locator(MODAL_SEL).first
    nxt = modal.locator(NEXT_SEL).last
    nxt.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    return click_next_modal(page)


def ensure_option_visible(
    page,
    option: str,
    combination_selects: list[str] | None = None,
    max_actions: int = 20,
) -> None:
    """
    Reach a view where ``option`` can be clicked.

    Zehitomo often shows several questions on one scrollable step — do not
    spam 次へ just because a previous answer is still visible in the DOM.
    """
    if option_visible(page, option):
        return
    if combination_selects and complete_multi_label_screen_and_next(
        page, combination_selects
    ):
        page.wait_for_timeout(600)
        if option_visible(page, option):
            return
    rewind_until_option(page, option)
    if option_visible(page, option):
        return
    for _ in range(max_actions):
        if option_visible(page, option):
            return
        if combination_selects:
            if complete_multi_label_screen_and_next(page, combination_selects):
                page.wait_for_timeout(600)
                if option_visible(page, option):
                    return
        if not click_next_modal(page):
            break
        page.wait_for_timeout(600)
    if not option_visible(page, option):
        raise RuntimeError(
            f"Cannot reach option {option!r} "
            f"(modal heading: {current_modal_heading(page)!r})"
        )


def click_option_in_modal(page, option: str) -> str:
    modal = page.locator(MODAL_SEL).first
    try:
        modal.wait_for(state="visible", timeout=10_000)
    except Exception as exc:
        raise RuntimeError(f"Request modal not visible: {exc}") from exc

    want = _normalize(option)
    for radio in modal.get_by_role("radio").all():
        name = _normalize(radio.get_attribute("aria-label") or "")
        rid = radio.get_attribute("id") or ""
        if rid and not name:
            lab = modal.locator(f"label[for='{css_escape(rid)}']")
            if lab.count():
                name = _normalize(lab.first.inner_text())
        if labels_match(want, name):
            label = radio.locator("xpath=ancestor::label[1]")
            if label.count():
                click_custom_radio_label(page, label.first)
            else:
                radio.click(force=True)
                page.wait_for_timeout(400)
            return "radio-role"

    kind = choose_in_root(modal, option)
    if kind:
        page.wait_for_timeout(300)
        return kind

    for label in modal.locator("label").all():
        if labels_match(want, label.inner_text()):
            label.scroll_into_view_if_needed()
            label.click()
            inner = label.locator("input[type='radio']")
            if inner.count():
                click_custom_radio_label(page, label)
            else:
                inner2 = label.locator("input[type='checkbox']")
                if inner2.count():
                    try:
                        inner2.first.check(force=True)
                    except Exception:
                        label.click()
                else:
                    label.click()
                page.wait_for_timeout(400)
            return "label"

    raise RuntimeError(
        f"Could not click {option!r} in modal "
        f"(heading: {current_modal_heading(page)!r})"
    )


def css_escape(ident: str) -> str:
    return ident.replace(":", "\\:")


def apply_step_answer(
    page,
    option: str,
    combination_selects: list[str],
) -> tuple[str, list[str]]:
    """
    Select one combination answer. Does not click 次へ — next step may be on
    the same modal page (e.g. 戸建 + ペット on one screen).
    """
    ensure_option_visible(page, option, combination_selects)
    try:
        kind = click_option_in_modal(page, option)
    except RuntimeError:
        kind = choose_option(page, option)
        if kind is None:
            raise RuntimeError(
                f"Could not click option {option!r} "
                f"(heading: {current_modal_heading(page)!r})"
            ) from None
    extra = fill_remaining_labels_on_scroll(page, combination_selects)
    if complete_multi_label_screen_and_next(page, combination_selects):
        page.wait_for_timeout(600)
    return kind, extra


def open_fresh_request_form(page) -> None:
    """CTA modal — new questionnaire, not hero-banner draft resume."""
    close_request_modal_if_open(page)
    page.wait_for_timeout(400)
    cta = page.locator(CTA_SEL)
    if not cta.count():
        ensure_form_surface(page)
        return
    cta.first.scroll_into_view_if_needed()
    cta.first.click()
    page.wait_for_selector(MODAL_SEL, state="visible", timeout=25_000)
    page.wait_for_timeout(800)


def active_form_root(page):
    modal = page.locator(MODAL_SEL)
    if modal.count():
        try:
            if modal.first.is_visible():
                return modal.first
        except Exception:
            pass
    for root in iter_form_roots(page):
        return root
    return None


def open_request_form(page, service_url: str) -> None:
    """Fresh questionnaire: service page, no stale modal."""
    page.goto(service_url, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(1200)
    close_request_modal_if_open(page)
    page.wait_for_timeout(400)


def ensure_form_surface(page):
    """Use inline hero/jumbotron form when present; else open CTA modal."""
    if any(True for _ in iter_form_roots(page)):
        return
    modal = page.locator(MODAL_SEL)
    if modal.count() and modal.first.is_visible():
        return
    cta = page.locator(CTA_SEL)
    if cta.count():
        cta.first.scroll_into_view_if_needed()
        cta.first.click()
    page.wait_for_selector(MODAL_SEL, timeout=25_000)
    page.wait_for_timeout(800)


def ensure_modal(page):
    ensure_form_surface(page)
    return page.locator(MODAL_SEL).first


def click_home_entry_button(page, option: str) -> bool:
    """
    Service hero: HomeRequestFormEntry_container → pick 戸建 / 集合住宅 / その他, then modal opens.
    """
    container = page.locator(PAGE_ENTRY_SEL)
    if not container.count():
        return False
    root = container.first
    try:
        if not root.is_visible():
            return False
    except Exception:
        return False
    want = _normalize(option)
    for text in root.locator(ENTRY_BUTTON_TEXT_SEL).all():
        if labels_match(want, text.inner_text()):
            text.locator("xpath=ancestor::button[1]").first.click()
            page.wait_for_timeout(900)
            return True
    for btn in root.locator(HERO_ENTRY_BUTTON_SEL).all():
        try:
            if labels_match(want, btn.inner_text()):
                btn.scroll_into_view_if_needed()
                btn.click()
                page.wait_for_timeout(900)
                return True
        except Exception:
            continue
    for img in root.locator(f"{HERO_ENTRY_BUTTON_SEL} img[alt], button img[alt]").all():
        alt = img.get_attribute("alt") or ""
        if labels_match(want, alt):
            img.locator("xpath=ancestor::button[1]").first.click()
            page.wait_for_timeout(900)
            return True
    return False


def click_page_entry(page, option: str) -> bool:
    return click_home_entry_button(page, option)


def choose_wizard_radio(page, option: str) -> str | None:
    if wizard_root(page) is None:
        return None
    want = _normalize(option)
    scopes = list(iter_visible_wizard_steps(page))
    if not scopes:
        root = wizard_root(page)
        scopes = [root] if root is not None else []

    for step in scopes:
        for label_p in step.locator(RADIO_LABEL_SEL).all():
            try:
                if not label_p.is_visible():
                    continue
            except Exception:
                continue
            if not labels_match(want, label_p.inner_text()):
                continue
            parent = label_p.locator("xpath=ancestor::label[1]")
            if parent.count():
                click_custom_radio_label(page, parent.first)
            else:
                click_custom_radio_label(page, label_p)
            return "wizard-radio-label"

        for label in step.locator(RADIO_LABEL_CONTAINER_SEL).all():
            try:
                if not label.is_visible():
                    continue
            except Exception:
                continue
            if not labels_match(want, label.inner_text()):
                continue
            click_custom_radio_label(page, label)
            return "wizard-radio"
    return None


def click_wizard_next_enabled(page, timeout_ms: int = 15_000) -> bool:
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        root = wizard_root(page)
        scopes = []
        if root is not None:
            scopes.append(root)
        scopes.append(page)
        for scope in scopes:
            nxt = scope.locator(NEXT_SEL).last
            if not nxt.count():
                continue
            try:
                if nxt.is_visible() and not nxt.is_disabled():
                    nxt.scroll_into_view_if_needed()
                    nxt.click()
                    page.wait_for_timeout(900)
                    return True
            except Exception:
                continue
        page.wait_for_timeout(250)
    return False


def apply_wizard_step(page, option: str) -> str:
    """One wizard screen: radio by label, then enabled 次へ."""
    wait_for_wizard(page)
    kind = choose_wizard_radio(page, option)
    if not kind:
        try:
            kind = click_option_in_modal(page, option)
        except RuntimeError as exc:
            raise RuntimeError(
                f"Could not click option {option!r} "
                f"(heading: {current_wizard_heading(page)!r})"
            ) from exc
    page.wait_for_timeout(300)
    if not click_wizard_next_enabled(page):
        raise RuntimeError(
            f"次へ stayed disabled after {option!r} "
            f"(heading: {current_wizard_heading(page)!r})"
        )
    return kind


def hero_entry_visible(page) -> bool:
    loc = page.locator(PAGE_ENTRY_SEL)
    if not loc.count():
        return False
    try:
        return loc.first.is_visible()
    except Exception:
        return False


def is_hero_only_option(page, option: str) -> bool:
    container = page.locator(PAGE_ENTRY_SEL)
    if not container.count():
        return False
    root = container.first
    want = _normalize(option)
    for text in root.locator(ENTRY_BUTTON_TEXT_SEL).all():
        if labels_match(want, text.inner_text()):
            return True
    for img in root.locator("img[alt]").all():
        if labels_match(want, img.get_attribute("alt") or ""):
            return True
    return False


def property_type_step_done(page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                  const el = document.getElementById('propertyType');
                  if (!el) return false;
                  const cls = el.className || '';
                  return cls.includes('Wizard_hide') || cls.includes('hide');
                }"""
            )
        )
    except Exception:
        return False


def prune_hero_pending_after_entry(page, pending: list[str]) -> list[str]:
    """Hero choice is consumed when wizard is open and propertyType step is hidden."""
    if not wizard_root(page) or not property_type_step_done(page):
        return pending
    return [p for p in pending if not is_hero_only_option(page, p)]


def option_satisfied_on_screen(page, option: str) -> bool:
    for step in iter_visible_wizard_steps(page):
        for radio in step.locator("input[type='radio']:checked").all():
            label = radio.locator("xpath=ancestor::label[1]")
            if label.count() and labels_match(option, label.first.inner_text()):
                return True
    return False


def visible_unanswered_pending(page, pending: list[str]) -> list[str]:
    return [
        p
        for p in pending
        if not option_satisfied_on_screen(page, p) and option_visible(page, p)
    ]


def can_click_next_now(page) -> bool:
    scopes: list = []
    root = wizard_root(page)
    if root is not None:
        scopes.append(root)
    modal = page.locator(MODAL_SEL)
    if modal.count():
        try:
            if modal.first.is_visible():
                scopes.append(modal.first)
        except Exception:
            pass
    scopes.append(page)
    for scope in scopes:
        nxt = scope.locator(NEXT_SEL).last
        if not nxt.count():
            continue
        try:
            if nxt.is_visible() and not nxt.is_disabled():
                return True
        except Exception:
            continue
    return False


def scroll_wizard_body(page) -> None:
    for sel in (
        "[class*='WizardStep_body']",
        "[class*='wizard-step-body']",
        WIZARD_FORM_SEL,
        MODAL_SEL,
    ):
        loc = page.locator(sel)
        if not loc.count():
            continue
        try:
            loc.first.evaluate("el => el.scrollBy(0, Math.min(420, el.scrollHeight))")
            page.wait_for_timeout(350)
            return
        except Exception:
            continue


def click_pending_option(page, option: str) -> str | None:
    if option_satisfied_on_screen(page, option):
        return "already-selected"
    if hero_entry_visible(page) and is_hero_only_option(page, option):
        if click_home_entry_button(page, option):
            try:
                wait_for_wizard(page, timeout=20_000)
            except Exception:
                pass
            return "home-entry-button"
    kind = choose_wizard_radio(page, option)
    if kind:
        return kind
    if wizard_root(page) is not None:
        try:
            return click_option_in_modal(page, option)
        except RuntimeError:
            pass
    if click_home_entry_button(page, option):
        try:
            wait_for_wizard(page, timeout=20_000)
        except Exception:
            pass
        return "home-entry-button"
    return None


def fill_combination_unordered(page, selects: list[str]) -> list[dict]:
    """
    Answer the form by matching any visible control to remaining sheet values.

    JSON step order does not matter; each select value is clicked at most once.
    """
    pending = [s for s in selects if not _is_postal(s)]
    actions: list[dict] = []
    max_rounds = 100
    scroll_attempts = 0

    for _ in range(max_rounds):
        if not pending:
            break

        pending = prune_hero_pending_after_entry(page, pending)
        still: list[str] = []
        for want in pending:
            if option_satisfied_on_screen(page, want):
                actions.append(
                    {
                        "type": "already",
                        "value": want,
                        "heading": current_wizard_heading(page),
                    }
                )
            else:
                still.append(want)
        pending = still
        if not pending:
            break

        targets = visible_unanswered_pending(page, pending)
        if hero_entry_visible(page):
            hero_targets = [p for p in pending if is_hero_only_option(page, p)]
            for h in hero_targets:
                if h not in targets:
                    targets.append(h)
        if not targets:
            targets = list(pending)

        clicked_this_round: list[str] = []
        for want in targets:
            if want not in pending:
                continue
            kind = click_pending_option(page, want)
            if kind is None:
                continue
            if kind == "already-selected":
                pending.remove(want)
                actions.append(
                    {
                        "type": "already",
                        "value": want,
                        "heading": current_wizard_heading(page),
                    }
                )
                continue
            pending.remove(want)
            clicked_this_round.append(want)
            actions.append(
                {
                    "type": "click",
                    "value": want,
                    "kind": kind,
                    "heading": current_wizard_heading(page),
                }
            )
            page.wait_for_timeout(400)

        if clicked_this_round:
            scroll_attempts = 0
            continue

        visible = visible_unanswered_pending(page, pending)
        if visible:
            scroll_wizard_body(page)
            scroll_attempts += 1
            if scroll_attempts < 8:
                continue

        if address_visible(page) and not pending:
            break

        if visible_unanswered_pending(page, pending):
            if scroll_attempts < 8:
                scroll_wizard_body(page)
                scroll_attempts += 1
                continue
            raise RuntimeError(
                f"Visible but unclicked: {visible_unanswered_pending(page, pending)!r} "
                f"(heading: {current_wizard_heading(page)!r})"
            )

        if can_click_next_now(page):
            if click_wizard_next_enabled(page, timeout_ms=4000):
                actions.append(
                    {
                        "type": "next",
                        "heading": current_wizard_heading(page),
                    }
                )
                scroll_attempts = 0
                page.wait_for_timeout(400)
                continue
            if click_next_modal(page):
                actions.append(
                    {"type": "next", "heading": current_wizard_heading(page)}
                )
                scroll_attempts = 0
                continue

        if hero_entry_visible(page) and pending:
            raise RuntimeError(
                f"Hero visible but no match in pending {pending!r}"
            )

        raise RuntimeError(
            f"Stuck with pending {pending!r} "
            f"(heading: {current_wizard_heading(page)!r})"
        )

    if pending:
        raise RuntimeError(f"Unanswered after loop: {pending!r}")
    return actions


def labels_match(want: str, label: str) -> bool:
    want = _normalize(want)
    label = _normalize(label)
    if not want or not label:
        return False
    if want == label:
        return True
    if want in label or label in want:
        return True
    return False


def choose_in_root(root, option: str) -> str | None:
    want = _normalize(option)
    for selector, label_xpath in (
        ("input[type='radio']", "xpath=ancestor::label"),
        ("input[type='checkbox']", "xpath=parent::*//label"),
    ):
        for control in root.locator(selector).all():
            label = control.locator(label_xpath)
            if labels_match(want, label.inner_text()):
                label.click()
                return "radio"
    for text in root.locator(ENTRY_BUTTON_TEXT_SEL).all():
        if labels_match(want, text.inner_text()):
            text.locator("xpath=ancestor::button").first.click()
            return "button"
    return None


def choose_option(page, option: str) -> str | None:
    """Prefer the visible modal; fall back to hero/jumbotron inline form."""
    want = _normalize(option)
    root = active_form_root(page)
    if root is None:
        ensure_form_surface(page)
        root = active_form_root(page)
    if root is None:
        return None
    kind = choose_in_root(root, option)
    if kind:
        return kind
    for label in root.locator("label").all():
        if labels_match(want, label.inner_text()):
            label.click()
            return "label"
    try:
        modal = page.locator(MODAL_SEL)
        if modal.count() and modal.first.is_visible():
            return None
    except Exception:
        pass
    try:
        btn = page.get_by_role("button", name=want, exact=True)
        if btn.count():
            btn.first.click(timeout=8000)
            return "role-button"
    except Exception:
        pass
    return None


def click_next(page) -> bool:
    for root in iter_form_roots(page):
        nxt = root.locator(NEXT_SEL)
        if not nxt.count():
            continue
        btn = nxt.last
        try:
            if btn.is_visible() and not btn.is_disabled():
                btn.click()
                page.wait_for_timeout(900)
                return True
        except Exception:
            continue
    for btn in page.locator(NEXT_SEL).all():
        try:
            if btn.is_visible() and not btn.is_disabled():
                btn.click()
                page.wait_for_timeout(900)
                return True
        except Exception:
            continue
    return False


def advance_after_choice(page, kind: str | None) -> None:
    if kind and kind != "button":
        click_next(page)


def address_visible(page) -> bool:
    field = page.locator(ADDRESS_INPUT_SEL)
    try:
        return field.count() > 0 and field.first.is_visible()
    except Exception:
        return False


def advance_until_address(
    page,
    combination_selects: list[str] | None = None,
    max_clicks: int = 12,
) -> None:
    if address_visible(page):
        return
    for _ in range(max_clicks):
        if address_visible(page):
            return
        if combination_selects:
            fill_remaining_labels_on_scroll(page, combination_selects)
            complete_multi_label_screen_and_next(page, combination_selects)
        if (
            not click_wizard_next_enabled(page, timeout_ms=2500)
            and not click_next_modal(page)
            and not click_next(page)
        ):
            break
        page.wait_for_timeout(500)
    page.locator(ADDRESS_INPUT_SEL).wait_for(state="visible", timeout=60_000)


def _address_step_roots(page):
    roots = []
    modal = page.locator(MODAL_SEL)
    if modal.count():
        try:
            if modal.first.is_visible():
                roots.append(modal.first)
        except Exception:
            pass
    form = page.locator(WIZARD_FORM_SEL)
    if form.count():
        try:
            if form.first.is_visible():
                roots.append(form.first)
        except Exception:
            pass
    if wizard_root(page) is not None:
        wr = wizard_root(page)
        if wr not in roots:
            roots.append(wr)
    roots.append(page)
    return roots


def scroll_address_step_into_view(page) -> None:
    for root in _address_step_roots(page):
        for sel in (
            ADDRESS_INPUT_SEL,
            "[id='address']",
            "[class*='MapSearch']",
            "[class*='WizardStep_body']",
        ):
            loc = root.locator(sel) if root != page else page.locator(sel)
            if not loc.count():
                continue
            try:
                loc.first.scroll_into_view_if_needed()
                page.wait_for_timeout(300)
                return
            except Exception:
                continue


def confirm_postal_on_map(page, postal: str) -> None:
    """Trigger geocode / pick suggestion so 「プロを見る」 enables."""
    scroll_address_step_into_view(page)
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)
    page.keyboard.press("Enter")
    page.wait_for_timeout(800)
    for sel in (
        "[class*='MapSearch'] button",
        "[class*='map-search'] button",
        "button[class*='SearchBox']",
        "#map-search-box-search-input ~ button",
        "button[aria-label*='検索']",
    ):
        btn = page.locator(sel)
        if not btn.count():
            continue
        try:
            b = btn.first
            if b.is_visible():
                b.click(timeout=3000)
                page.wait_for_timeout(1000)
                break
        except Exception:
            continue
    prefix = postal.split("-")[0] if "-" in postal else postal[:3]
    for sel in (
        f"[role='option']:has-text('{postal}')",
        f"[role='option']:has-text('{prefix}')",
        "[role='listbox'] [role='option']",
        "[role='option']",
        "[class*='suggestion']",
        "[class*='Suggestion']",
    ):
        opt = page.locator(sel)
        if not opt.count():
            continue
        try:
            choice = opt.first
            if choice.is_visible(timeout=2500):
                choice.click(timeout=5000)
                page.wait_for_timeout(1000)
                return
        except Exception:
            continue
    page.wait_for_timeout(1500)


def click_pro_miru_submit(page, timeout_ms: int = 45_000) -> bool:
    """Address step submit — only 「プロを見る」, not wizard 次へ."""
    deadline = time.time() + timeout_ms / 1000
    scroll_address_step_into_view(page)
    while time.time() < deadline:
        for root in _address_step_roots(page):
            scopes = (root,)
            for loc_kind in ("role", "text"):
                try:
                    if loc_kind == "role":
                        loc = root.get_by_role("button", name=re.compile("プロを見る"))
                    else:
                        loc = root.locator("button:has-text('プロを見る')")
                    if not loc.count():
                        continue
                    for i in range(loc.count()):
                        btn = loc.nth(i)
                        if not btn.is_visible():
                            continue
                        btn.scroll_into_view_if_needed()
                        if btn.is_disabled():
                            continue
                        btn.click(timeout=10_000)
                        page.wait_for_timeout(1200)
                        return True
                except Exception:
                    continue
        # Map still loading — footer button stays disabled
        scroll_address_step_into_view(page)
        page.wait_for_timeout(500)
    return False


def wait_after_postal_submit(page, timeout_ms: int = 45_000) -> str:
    """Until /request/ URL, duplicate gate, apply list, or login gate."""
    deadline = time.time() + timeout_ms / 1000
    last = ""
    while time.time() < deadline:
        url = page.url or ""
        if "/request/" in url:
            return "request_url"
        snap = snapshot(page, limit=30)
        flags = snap.get("flags") or {}
        if flags.get("hasApplyList"):
            return "apply_list"
        if flags.get("hasNewRequest") or flags.get("hasDuplicateRequest"):
            return "duplicate_gate"
        if login_gate_visible(page, snap):
            return "login_gate"
        if captcha_blocks_scrape(snap):
            print("  [postal] captcha / Turnstile detected after プロを見る")
            return "captcha"
        state = (
            f"url={url[:60]} modal={flags.get('hasModal')} "
            f"new={flags.get('hasNewRequest')}"
        )
        if state != last:
            print(f"  [postal] waiting… {state}")
            last = state
        page.wait_for_timeout(750)
    return "timeout"


def fill_postal(page, postal: str, combination_selects: list[str] | None = None) -> str:
    advance_until_address(page, combination_selects)
    field = page.locator(ADDRESS_INPUT_SEL)
    field.wait_for(state="visible", timeout=60_000)
    field.click()
    field.fill("")
    page.wait_for_timeout(200)
    field.fill(postal)
    page.wait_for_timeout(400)
    confirm_postal_on_map(page, postal)
    if not click_pro_miru_submit(page):
        shot = SCREEN_DIR / "postal_pro_miru_fail.png"
        try:
            page.screenshot(path=str(shot), full_page=False)
            extra = f" Screenshot: {shot}"
        except Exception:
            extra = ""
        raise RuntimeError(
            "Could not click enabled 「プロを見る」 on address step "
            "(pick a postal suggestion in the map dropdown if the button stays gray)."
            + extra
        )
    return wait_after_postal_submit(page)


APPLY_LIST_SEL = "[data-test-id='apply-list']"
CONTRACTOR_ITEM_SEL = "react-apply-list-item"
EMAIL_STEP_SEL = "button[data-test-id='request-email-step']"


def click_labeled_control(
    page,
    label: str,
    timeout_ms: int = 8000,
    *,
    prefer_modal: bool = False,
) -> bool:
    roots = []
    if prefer_modal:
        for sel in ("[role='dialog']", MODAL_SEL, "[class*='Modal_container']"):
            loc = page.locator(sel)
            if loc.count():
                try:
                    if loc.first.is_visible():
                        roots.append(loc.first)
                except Exception:
                    continue
    roots.append(page)

    for root in roots:
        scoped = [
            root.get_by_role("button", name=label),
            root.get_by_role("link", name=label),
            root.locator(f"button:has-text('{label}')"),
            root.get_by_text(label, exact=True),
        ]
        for loc in scoped:
            try:
                if not loc.count():
                    continue
                target = loc.first
                if not target.is_visible():
                    continue
                target.click(timeout=timeout_ms)
                return True
            except Exception:
                continue
    return False


def try_post_gates(page) -> list[str]:
    """
    Agent step 6 (prompt.py): duplicate-request modal → 「新しく依頼を出す」.
    """
    notes: list[str] = []
    label = "新しく依頼を出す"
    if click_labeled_control(page, label, prefer_modal=True):
        notes.append(f"clicked:{label}")
        page.wait_for_timeout(1500)
        wait_for_request_destination(page, timeout_ms=30_000)
        return notes
    snap = snapshot(page, limit=40)
    flags = snap.get("flags") or {}
    if (
        flags.get("hasNewRequest")
        or flags.get("hasDuplicateRequest")
        or flags.get("hasPrevRequest")
    ):
        notes.append(f"visible_in_dom_but_click_failed:{label}")
    else:
        notes.append("(no duplicate-request gate detected)")
    return notes


def wait_for_request_destination(page, timeout_ms: int = 30_000) -> str:
    """After duplicate gate or プロを見る — land on /request/ or apply list."""
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        url = page.url or ""
        if "/request/" in url:
            return "request_url"
        snap = snapshot(page, limit=20)
        flags = snap.get("flags") or {}
        if flags.get("hasApplyList"):
            return "apply_list"
        page.wait_for_timeout(500)
    return "timeout"


def wait_and_observe_post_gate(page, wait_s: int = 60) -> dict:
    """Agent ``wait_one_minute``: poll URL/flags while the request page loads."""
    print(
        f"\n[post-gate] Waiting {wait_s}s for contractor list / request page "
        "(same as agent wait_one_minute)..."
    )
    timeline: list[dict] = []
    if wait_s <= 0:
        snap = snapshot(page, limit=120)
        return {"timeline": timeline, "final_snap": snap}

    interval = 15 if wait_s >= 45 else max(5, wait_s // 3)
    elapsed = 0
    while elapsed < wait_s:
        chunk = min(interval, wait_s - elapsed)
        page.wait_for_timeout(chunk * 1000)
        elapsed += chunk
        snap = snapshot(page, limit=80)
        entry = {
            "elapsed_s": elapsed,
            "url": snap.get("url", ""),
            "flags": snap.get("flags") or {},
        }
        timeline.append(entry)
        flags = entry["flags"]
        captcha_now = captcha_blocks_scrape(snap)
        print(
            f"  [{elapsed}s] apply_list={flags.get('hasApplyList')} "
            f"login_gate={flags.get('hasLoginGate')} "
            f"turnstile={flags.get('hasTurnstile')} "
            f"captcha={captcha_now} "
            f"url={str(entry['url'])[:70]}"
        )
        if captcha_now:
            print("  [post-gate] Captcha blocked — stopping wait (rotate will switch profile)")
            return {
                "timeline": timeline,
                "final_snap": snap,
                "captcha": True,
            }
    final_snap = snapshot(page, limit=120)
    return {"timeline": timeline, "final_snap": final_snap, "captcha": False}


def login_gate_visible(page, snap: dict | None = None) -> bool:
    if snap is None:
        snap = snapshot(page, limit=40)
    flags = snap.get("flags") or {}
    if flags.get("hasLoginGate"):
        return True
    try:
        if page.locator(EMAIL_STEP_SEL).count():
            btn = page.locator(EMAIL_STEP_SEL).first
            if btn.is_visible():
                return True
    except Exception:
        pass
    modal = page.locator(MODAL_SEL)
    if modal.count():
        try:
            if modal.first.is_visible():
                text = _normalize(modal.first.inner_text())
                if "LINE" in text and ("メール" in text or "パスワード" in text):
                    return True
        except Exception:
            pass
    return False


def pause_for_login_gate(page) -> None:
    """Agent ``wait_for_manual_login`` (LINE + email gate, not Cloudflare)."""
    print(
        "\n[login-gate] LINE / email verification modal detected.\n"
        "Complete login in the Chrome window (same as agent + VNC), then press ENTER."
    )
    try:
        input("Press ENTER when login gate is finished: ")
    except EOFError:
        print("(non-interactive: skipping 90s pause)")
        page.wait_for_timeout(90_000)
    page.wait_for_timeout(1500)


def captcha_blocks_scrape(snap: dict) -> bool:
    return is_cloudflare_block(snap)


def dismiss_request_onboarding(page, max_clicks: int = 6) -> list[str]:
    """Coach marks on new request page (「次へ」 overlays)."""
    notes: list[str] = []
    for _ in range(max_clicks):
        try:
            btn = page.get_by_role("button", name="次へ")
            if not btn.count() or not btn.first.is_visible():
                break
            btn.first.click(timeout=3000)
            notes.append("coach:次へ")
            page.wait_for_timeout(700)
        except Exception:
            break
    return notes


def contractor_list_items(page):
    loc = page.locator(CONTRACTOR_ITEM_SEL)
    if loc.count():
        return loc
    return page.locator(f"{APPLY_LIST_SEL} {CONTRACTOR_ITEM_SEL}")


def explore_first_contractor(page, run_id: str) -> dict:
    """
    Agent step 7 (first contractor only): list → open chat → chat scrape JS.
    """
    items = contractor_list_items(page)
    if not items.count():
        return {"error": "no_apply_list_items", "item_count": 0}
    try:
        name_preview = _normalize(items.first.inner_text())[:120]
    except Exception:
        name_preview = ""
    items.first.click(timeout=10_000)
    page.wait_for_timeout(2500)
    chat = page.evaluate(CHAT_CONTENT_JS)
    if not isinstance(chat, dict):
        chat = {}
    return {
        "item_count": items.count(),
        "clicked_preview": name_preview,
        "url": page.url,
        "chat_text_preview": (chat.get("text") or "")[:2000],
        "chat_hrefs": (chat.get("hrefs") or [])[:20],
    }


def discover_contractor_area(page, wait_s: int) -> dict:
    if wait_s > 0:
        page.wait_for_timeout(wait_s * 1000)
    return snapshot(page, limit=120)


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture Zehitomo locators to docs/locators/")
    parser.add_argument("--profile", default="alamin")
    parser.add_argument("--service", default="エアコンクリーニング")
    parser.add_argument(
        "--options",
        default=str(ROOT / "combination_creation/Output/エアコンクリーニング_air-conditioner-cleaner.json"),
    )
    parser.add_argument("--combination", default="combination1")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Often blocked by Cloudflare; default is headed Chrome",
    )
    parser.add_argument(
        "--playwright-launch",
        action="store_true",
        help=(
            "Use Playwright launch_persistent_context (often Cloudflare-blocked). "
            "Default is real Chrome + CDP attach."
        ),
    )
    parser.add_argument(
        "--attach-cdp",
        type=int,
        default=None,
        metavar="PORT",
        help="Attach to Chrome you already started with --remote-debugging-port=PORT",
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="Use PROXY_URL / with_proxy.sh (optional)",
    )
    parser.add_argument("--no-contractors", action="store_true", help="Stop after postal / gates")
    parser.add_argument(
        "--gate-wait",
        type=int,
        default=60,
        help="Seconds after 「新しく依頼を出す」 (agent wait_one_minute)",
    )
    parser.add_argument(
        "--list-wait",
        type=int,
        default=0,
        help="Extra seconds before contractor snapshot (after --gate-wait)",
    )
    parser.add_argument(
        "--camoufox",
        action="store_true",
        help=(
            "Use Camoufox (stealth Firefox) instead of Chrome CDP — helps bypass "
            "post-postal Cloudflare/Turnstile. Login: python scripts/login_camoufox.py PROFILE"
        ),
    )
    args = parser.parse_args()
    if args.camoufox and args.attach_cdp is not None:
        parser.error("--camoufox cannot be used with --attach-cdp")
    if args.camoufox and args.playwright_launch:
        parser.error("--camoufox cannot be used with --playwright-launch")

    options_path = Path(args.options)
    data = load_options(options_path)
    if args.service not in data:
        raise KeyError(f"Service {args.service!r} not in {options_path}")
    service = data[args.service]
    combos = dict(list_combinations(service))
    if args.combination not in combos:
        raise KeyError(f"{args.combination} not found")
    combo = combos[args.combination]
    steps = combo.get("steps") or []
    answers = answers_from_steps(steps)
    service_url = service.get("service_url", "")
    if not service_url.startswith("http"):
        service_url = BASE_URL + (service_url if service_url.startswith("/") else "/" + service_url)

    if args.camoufox:
        from hardcoded.camoufox import camoufox_profile_path

        profile = camoufox_profile_path(args.profile)
        if not profile.is_dir():
            raise FileNotFoundError(
                f"Camoufox profile missing: {profile}\n"
                f"Log in first: python scripts/login_camoufox.py {args.profile}"
            )
    else:
        profile = profile_path(args.profile)
        if not profile.is_dir():
            raise FileNotFoundError(f"Chrome profile missing: {profile}")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    SCREEN_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{args.profile}_{args.combination}_{stamp}"

    index: list[str] = [
        "# Zehitomo locator discovery",
        "",
        f"- **Run:** `{run_id}`",
        f"- **Profile:** `{args.profile}`",
        f"- **Service:** {args.service}",
        f"- **Combination:** {args.combination}",
        f"- **Answers:** `{json.dumps(answers, ensure_ascii=False)}`",
        "- **Form strategy:** match any visible option to remaining sheet values (order-independent)",
        f"- **Service URL:** {service_url}",
        f"- **Browser:** `{'camoufox' if args.camoufox else 'chrome-cdp'}`",
        "",
        "## Files",
        "",
    ]

    phases_written: list[tuple[str, Path]] = []

    def write_phase(name: str, content: str) -> None:
        path = DOCS_DIR / f"{name}.md"
        path.write_text(content, encoding="utf-8")
        phases_written.append((name, path))
        index.append(f"- [{name}.md](./{name}.md)")

    from app.services.proxy import start_local_proxy  # noqa: E402
    from playwright.sync_api import sync_playwright

    local_proxy = start_local_proxy() if args.proxy else None
    proxy_args = local_proxy.chrome_args if local_proxy else None
    headless = args.headless

    cdp_handle: ChromeCdpHandle | None = None
    browser = None
    pw_context = None

    def close_browser_session() -> None:
        nonlocal browser, pw_context, cdp_handle
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
            browser = None
        if pw_context is not None:
            try:
                pw_context.close()
            except Exception:
                pass
            pw_context = None
        stop_chrome_cdp(cdp_handle)
        cdp_handle = None

    def discover_on_page(page) -> None:
            page.goto(service_url, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(1500)
            snap = snapshot(page)
            shot = SCREEN_DIR / f"{run_id}_00_service.png"
            page.screenshot(path=str(shot), full_page=False)

            if is_cloudflare_block(snap):
                if args.camoufox:
                    print(
                        "\nCloudflare block in Camoufox — solve it in the Firefox window,\n"
                        "then press ENTER."
                    )
                elif not args.playwright_launch:
                    print(
                        "\nCloudflare block page detected.\n"
                        "In the Chrome window: complete the check / open zehitomo.com normally,\n"
                        "or re-run with: python scripts/discover_locators.py --camoufox ...\n"
                        "then return here."
                    )
                    try:
                        input("Press ENTER when the real Zehitomo page is visible: ")
                    except EOFError:
                        pass
                    page.goto(service_url, wait_until="domcontentloaded", timeout=60_000)
                    page.wait_for_timeout(1500)
                    snap = snapshot(page)
                    shot = SCREEN_DIR / f"{run_id}_00_service_retry.png"
                    page.screenshot(path=str(shot), full_page=False)

            if is_cloudflare_block(snap):
                write_phase(
                    "99-cloudflare-blocked",
                    "# 99 — Cloudflare block\n\n"
                    "Discovery stopped: Zehitomo returned a Cloudflare block page.\n\n"
                    "**Fix:** quit Chrome (Cmd+Q), then run **without** `--playwright-launch`:\n"
                    "```bash\n"
                    "python scripts/discover_locators.py --profile alamin --combination combination1\n"
                    "```\n"
                    "Default mode starts **real Chrome + CDP** (same as login), not Playwright's "
                    "automation browser.\n\n"
                    "When prompted, solve the challenge in the Chrome window and press ENTER.\n",
                )
                (DOCS_DIR / "README.md").write_text("\n".join(index), encoding="utf-8")
                print("Cloudflare block — partial docs written.")
                return

            write_phase(
                "01-service-page",
                md_snapshot("01 — Service page (before form)", snap)
                + f"\n\nScreenshot: `{shot.relative_to(ROOT)}`\n",
            )

            close_request_modal_if_open(page)
            page.wait_for_timeout(500)

            snap_before_form = snapshot(page)
            try:
                form_actions = fill_combination_unordered(page, answers)
            except RuntimeError as e:
                shot = SCREEN_DIR / f"{run_id}_form_fail.png"
                page.screenshot(path=str(shot), full_page=False)
                raise RuntimeError(
                    f"Form fill: {e} (screenshot: {shot.relative_to(ROOT)})"
                ) from e

            match_idx = 0
            for act in form_actions:
                if act["type"] == "click":
                    match_idx += 1
                    val = act["value"]
                    label = f"02-match-{match_idx:02d}-{_slug(val)}"
                    snap = snapshot(page)
                    shot = SCREEN_DIR / f"{run_id}_match{match_idx}.png"
                    page.screenshot(path=str(shot), full_page=False)
                    write_phase(
                        label,
                        md_snapshot(f"Matched 「{val}」 (order-independent)", snap)
                        + f"\n\nAction: `{act.get('kind')}` "
                        f"heading: `{act.get('heading')}`\n"
                        + f"Screenshot: `{shot.relative_to(ROOT)}`\n",
                    )
                elif act["type"] == "next":
                    snap = snapshot(page)
                    write_phase(
                        f"02-next-{_slug(act.get('heading') or 'wizard')}",
                        md_snapshot("次へ", snap)
                        + f"\n\nAfter heading: `{act.get('heading')}`\n",
                    )

            write_phase(
                "02-form-action-log",
                "# 02 — Form action log (unordered match)\n\n"
                f"Sheet values: `{json.dumps(answers, ensure_ascii=False)}`\n\n"
                "```json\n"
                + json.dumps(form_actions, ensure_ascii=False, indent=2)
                + "\n```\n\n### Before form\n"
                + md_snapshot("(service page)", snap_before_form)[:2500]
                + "\n",
            )

            postal_values = [a for a in answers if _is_postal(a)]
            for select in postal_values:
                label = f"02-postal-{_slug(select)}"
                ensure_form_surface(page)
                snap_before = snapshot(page)
                postal_outcome = fill_postal(page, select, answers)
                page.wait_for_timeout(1500)
                snap_after = snapshot(page, limit=100)
                shot = SCREEN_DIR / f"{run_id}_postal.png"
                page.screenshot(path=str(shot), full_page=False)
                write_phase(
                    label,
                    md_snapshot(f"Postal step — {select}", snap_after)
                    + f"\n\nPostal submit outcome: `{postal_outcome}`\n"
                    + "### Before submit\n"
                    + md_snapshot("(before)", snap_before)
                    + f"\nScreenshot: `{shot.relative_to(ROOT)}`\n",
                )
                if captcha_blocks_scrape(snap_after) and not args.camoufox:
                    shot_cap = SCREEN_DIR / f"{run_id}_postal_captcha.png"
                    page.screenshot(path=str(shot_cap), full_page=False)
                    write_phase(
                        "99-postal-captcha",
                        md_snapshot("99 — Captcha after postal (Chrome CDP)", snap_after)
                        + "\n\n**Bypass:** log in once in Camoufox, then re-run:\n\n"
                        "```bash\n"
                        "pip install 'camoufox[geoip]>=0.5.9'\n"
                        f"python scripts/login_camoufox.py {args.profile}\n"
                        "python scripts/discover_locators.py --camoufox "
                        f"--profile {args.profile} --combination {args.combination}\n"
                        "```\n\n"
                        f"Screenshot: `{shot_cap.relative_to(ROOT)}`\n",
                    )
                    break
                if postal_outcome in ("request_url", "apply_list"):
                    gate_notes = [f"skipped_gate:{postal_outcome}"]
                else:
                    gate_notes = try_post_gates(page)
                snap_gates = snapshot(page, limit=100)
                write_phase(
                    "03-post-form-gates",
                    md_snapshot("03 — Right after プロを見る / gate click", snap_gates)
                    + "\n\nGate actions: "
                    + (", ".join(gate_notes) if gate_notes else "(none)")
                    + "\n",
                )
                if args.no_contractors:
                    break

                observe = wait_and_observe_post_gate(page, args.gate_wait)
                snap_after_wait = observe["final_snap"]
                shot_wait = SCREEN_DIR / f"{run_id}_after_gate_wait.png"
                page.screenshot(path=str(shot_wait), full_page=False)
                write_phase(
                    "03b-after-gate-wait",
                    md_snapshot(
                        f"03b — After {args.gate_wait}s wait (agent wait_one_minute)",
                        snap_after_wait,
                    )
                    + "\n\n### Observe timeline\n\n```json\n"
                    + json.dumps(observe["timeline"], ensure_ascii=False, indent=2)
                    + "\n```\n\n"
                    f"Screenshot: `{shot_wait.relative_to(ROOT)}`\n",
                )

                if captcha_blocks_scrape(snap_after_wait):
                    shot_cap = SCREEN_DIR / f"{run_id}_captcha.png"
                    page.screenshot(path=str(shot_cap), full_page=False)
                    write_phase(
                        "99-captcha-blocked",
                        md_snapshot("99 — Cloudflare / captcha after gate", snap_after_wait)
                        + f"\nScreenshot: `{shot_cap.relative_to(ROOT)}`\n",
                    )
                    break

                if login_gate_visible(page, snap_after_wait):
                    pause_for_login_gate(page)
                    snap_after_wait = snapshot(page, limit=120)
                    write_phase(
                        "03c-after-login-gate",
                        md_snapshot("03c — After manual login gate", snap_after_wait),
                    )

                coach = dismiss_request_onboarding(page)
                snap_list = discover_contractor_area(page, args.list_wait)
                shot = SCREEN_DIR / f"{run_id}_contractors.png"
                page.screenshot(path=str(shot), full_page=False)
                write_phase(
                    "04-contractor-ui",
                    md_snapshot("04 — Contractor list / chat area", snap_list)
                    + "\n\nOnboarding dismissed: "
                    + (", ".join(coach) if coach else "(none)")
                    + "\n\n"
                    + "**List locator:** `[data-test-id='apply-list']` → "
                    "`react-apply-list-item`\n\n"
                    f"Screenshot: `{shot.relative_to(ROOT)}`\n",
                )
                try:
                    explore = explore_first_contractor(page, run_id)
                    snap_chat = snapshot(page, limit=120)
                    shot = SCREEN_DIR / f"{run_id}_chat.png"
                    page.screenshot(path=str(shot), full_page=False)
                    write_phase(
                        "05-contractor-chat",
                        md_snapshot("05 — First contractor (agent step 7)", snap_chat)
                        + "\n\nExplore result:\n\n```json\n"
                        + json.dumps(explore, ensure_ascii=False, indent=2)
                        + "\n```\n\n"
                        + "**Chat scrape:** `CHAT_CONTENT_JS` in `app/services/browser.py`\n\n"
                        f"Screenshot: `{shot.relative_to(ROOT)}`\n",
                    )
                except Exception as e:
                    write_phase(
                        "05-contractor-chat",
                        f"# 05 — Contractor explore failed\n\n`{type(e).__name__}: {e}`\n",
                    )

            write_phase(
                "00-known-selectors",
                """# 00 — Known selectors (from zehitomo_combination.py + app)

            | Purpose | Selector |
            |---------|----------|
            | Hero entry (step 1) | `[class*='HomeRequestFormEntry_container']` → `button[class*='HomeRequestFormEntry_form-entry-button']` |
            | Hero button label | `[class*='form-entry-button-text']` or `img[alt]` |
            | Request modal root | `[data-test-id='request-form-modal']` |
            | Wizard form | `[data-test-id='request-form']` |
            | Wizard step title | `[class*='NewRequestFormHeader_title']` |
            | Wizard radio label | `[class*='RadioFieldRenderer_label']` |
            | Legacy modal title | `[class*='RequestFormEntry_title']` |
            | Open form CTA (fallback) | `button[class*='RequestFormCTA_button']` |
            | Postal input | `#map-search-box-search-input` |
            | Next | `button[data-test-id^='request-next']` |
            | Back | `button:has-text('戻る')` |
            | Email step marker | `button[data-test-id='request-email-step']` |
            | Chat scrape (JS) | See `CHAT_CONTENT_JS` in `app/services/browser.py` |

            Postal submit: click button containing **プロを見る** (discover run records actual `data-test-id` if present).

            Duplicate request: **新しく依頼を出す** → wait **60s** (`--gate-wait`, agent `wait_one_minute`).

            Contractor list: `[data-test-id='apply-list']` / `react-apply-list-item`.

            Login gate (LINE + email): pause like `wait_for_manual_login` — not captcha.

            Chat scrape: `CHAT_CONTENT_JS` in `app/services/browser.py`.
            """,
            )

            (DOCS_DIR / "README.md").write_text("\n".join(index), encoding="utf-8")

    try:
        if args.camoufox:
            from hardcoded.camoufox import (
                camoufox_persistent,
                camoufox_profile_path,
            )

            print(
                "Using Camoufox (stealth Firefox). Profile: "
                f"{camoufox_profile_path(args.profile).resolve()}"
            )
            proxy_dict = local_proxy.playwright_proxy if local_proxy else None
            with camoufox_persistent(
                args.profile,
                headless=headless,
                proxy=proxy_dict,
            ) as (_cam_ctx, page):
                discover_on_page(page)
        else:
            with sync_playwright() as p:
                if args.attach_cdp is not None:
                    wait_chrome_cdp(args.attach_cdp)
                    browser = p.chromium.connect_over_cdp(
                        f"http://127.0.0.1:{args.attach_cdp}"
                    )
                    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    print(f"Attached to Chrome CDP on port {args.attach_cdp}")
                elif args.playwright_launch:
                    print(
                        "Warning: Playwright-launched Chrome is often blocked by Cloudflare."
                    )
                    pw_context = launch_context(
                        p, profile, headless=headless, proxy_args=proxy_args
                    )
                    page = pw_context.pages[0] if pw_context.pages else pw_context.new_page()
                else:
                    cdp_handle = start_chrome_cdp(profile, proxy_args=proxy_args)
                    browser = p.chromium.connect_over_cdp(
                        f"http://127.0.0.1:{cdp_handle.port}"
                    )
                    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()

                discover_on_page(page)

    finally:
        close_browser_session()
        if local_proxy is not None:
            local_proxy.close()

    print(f"Wrote {len(phases_written)} phase file(s) under {DOCS_DIR.resolve()}")
    print(f"Index: {(DOCS_DIR / 'README.md').resolve()}")


if __name__ == "__main__":
    main()