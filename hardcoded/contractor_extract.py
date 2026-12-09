"""Extract phone, email, and location from Zehitomo request chat UI (hardcoded flow)."""

from __future__ import annotations

import re
from typing import Any

from app.services.browser import CHAT_CONTENT_JS
from app.services.urls import extract_other_website_urls, normalize_zehitomo_profile_url
from hardcoded.google_names import is_plausible_contractor_google_name

PHONE_RE = re.compile(
    r"(?<!\d)(?:0120[-−]?\d{1,4}[-−]?\d{3,4}|0\d{1,4}[-−]\d{1,4}[-−]\d{3,4}|0\d{9,10})(?!\d)"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
JAPAN_PLACE_RE = re.compile(r".*[都道府県].*[市区町村].*|.*[都道府県].+")

CHAT_SCROLL_SELECTORS = (
    "[class*='MessageList']",
    "[class*='message-list']",
    "[class*='ChatThread']",
    "[class*='ConversationPanel']",
    "[class*='ChatPanel']",
    "[class*='chat-panel']",
)

CHAT_HEADER_SELECTORS = (
    "[class*='ChatHeader']",
    "[class*='chat-header']",
    "[class*='ConversationHeader']",
    "[class*='ApplyHeader']",
    "[class*='MessageRoomHeader']",
)

CLICK_CHAT_HEADER_JS = """
(name) => {
  const list = document.querySelector('[data-test-id="apply-list"]');
  const listRight = list ? list.getBoundingClientRect().right : 0;
  const minLeft = listRight > 50 ? listRight + 24 : window.innerWidth * 0.26;
  const base = (name || '').replace(/さん$/, '').trim();
  const names = [name, base + 'さん', base].filter(Boolean);

  const isNameBlock = (el) => {
    const lines = (el.innerText || '').split('\\n').map((x) => x.trim()).filter(Boolean);
    return lines.some((l) => names.some((n) => l === n || l.startsWith(n + ' ')));
  };

  const tryClick = (el) => {
    if (!el) return false;
    try {
      el.click();
      return true;
    } catch (e) {
      return false;
    }
  };

  const customTags = [
    'react-apply-message-room-header',
    'react-message-room-header',
    'react-apply-room-header',
    'react-apply-detail-header',
  ];
  for (const tag of customTags) {
    const el = document.querySelector(tag);
    if (!el) continue;
    const r = el.getBoundingClientRect();
    if (r.left >= minLeft - 20 && r.top < 200 && tryClick(el)) return true;
  }

  let best = null;
  let bestScore = -1;
  for (const el of document.querySelectorAll(
    'a[href], button, [role="button"], [ng-click], [class*="Header"], [class*="header"]'
  )) {
    if (!isNameBlock(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.left < minLeft || r.top > 200 || r.height > 130 || r.width < 40) continue;
    const score = 1000 - r.top * 3 - r.width * 0.1 + (el.tagName === 'A' ? 50 : 0);
    if (score > bestScore) {
      bestScore = score;
      best = el;
    }
  }
  if (best && tryClick(best)) return true;

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const raw = (walker.currentNode.textContent || '').trim();
    if (!names.some((n) => raw === n)) continue;
    let el = walker.currentNode.parentElement;
    for (let depth = 0; depth < 10 && el; depth++) {
      const r = el.getBoundingClientRect();
      if (r.left >= minLeft && r.top < 200 && r.height <= 140 && r.width >= 60) {
        if (tryClick(el)) return true;
        break;
      }
      el = el.parentElement;
    }
  }
  return false;
}
"""

PRO_PROFILE_LOCATION_JS = """
() => {
  const p = document.querySelector(
    'p[class*="ProProfileHeader-module__location"], ' +
    '[class*="ProProfileHeader-module__location-container"] p'
  );
  return ((p && p.innerText) || '').trim();
}
"""

PROFILE_SIDEBAR_VISIBLE_JS = """
() => {
  const href = location.href || '';
  if (href.includes('activePage=proProfile')) return true;
  if (document.querySelector(
    'react-pro-profile-header, div.request-profile, [class*="ProProfileHeader-module__container"]'
  )) {
    return true;
  }
  const vw = window.innerWidth;
  const panels = [
    ...document.querySelectorAll(
      'div.request-profile, [class*="Drawer"], [class*="drawer"], [class*="SideSheet"], ' +
      '[class*="side-sheet"], [class*="ProfilePanel"], [class*="profile-panel"], aside'
    ),
  ];
  for (const p of panels) {
    const r = p.getBoundingClientRect();
    const text = p.innerText || '';
    if (r.width < 180 || r.left < vw * 0.35) continue;
    if (
      text.includes('クチコミ') ||
      text.includes('本人確認') ||
      text.includes('メール認証') ||
      text.includes('電話番号')
    ) {
      return true;
    }
  }
  return false;
}
"""

PRO_PROFILE_LOCATION_SELECTORS = (
    'p[class*="ProProfileHeader-module__location"]',
    '[class*="ProProfileHeader-module__location-container"] p',
    "div.request-profile p[class*='location']",
)

LOCATION_SIDEBAR_JS = """
() => {
  const isPlace = (s) => {
    if (!s || s.length < 4 || s.length > 80) return false;
    if (/クチコミ|評価|電話|メール|自己紹介/.test(s)) return false;
    return /[都道府県]/.test(s) || (/[市区町村郡]/.test(s) && /[\u3040-\u30ff\u4e00-\u9fff]/.test(s));
  };
  const bad = (s) => /クチコミ|評価|電話|メール|自己紹介/.test(s);
  const panels = [
    ...document.querySelectorAll(
      '[class*="Drawer"], [class*="drawer"], [class*="Sidebar"], ' +
      '[class*="ProfilePanel"], [class*="profile-panel"], [class*="ProProfile"]'
    ),
  ];
  for (const p of panels) {
    const r = p.getBoundingClientRect();
    if (r.width < 80 || r.height < 80) continue;
    const lines = (p.innerText || '').split('\\n').map((x) => x.trim()).filter(Boolean);
    const kuchi = lines.findIndex((l) => l.includes('クチコミ'));
    if (kuchi > 0) {
      for (let i = kuchi - 1; i >= 0 && i >= kuchi - 6; i--) {
        if (isPlace(lines[i]) && !bad(lines[i])) return lines[i];
      }
    }
    for (const line of lines) {
      if (isPlace(line) && !bad(line)) return line;
    }
  }
  for (const el of document.querySelectorAll('[class*="location"], [class*="Location"], [class*="Address"]')) {
    const t = (el.innerText || '').trim().split('\\n')[0];
    if (isPlace(t) && !bad(t)) return t;
  }
  return '';
}
"""


def _normalize(s: str) -> str:
    return " ".join((s or "").split())


def read_chat_header_name(page) -> str:
    """Contractor name from open chat column (preferred over apply-list preview)."""
    for sel in CHAT_HEADER_SELECTORS:
        loc = page.locator(sel)
        if not loc.count():
            continue
        try:
            if not loc.first.is_visible():
                continue
            text = _normalize(loc.first.inner_text())
            if text and len(text) >= 2:
                return text.split("\n")[0].strip()
        except Exception:
            continue
    try:
        main = page.locator("main").first
        if main.count():
            lines = [
                _normalize(line)
                for line in (main.inner_text() or "").split("\n")
                if _normalize(line)
            ]
            for line in lines[:12]:
                if not is_plausible_contractor_google_name(line):
                    continue
                if line.endswith("さん") or "さん" in line[:24]:
                    return line[:80]
    except Exception:
        pass
    return ""


def contractor_name_hint(list_text: str) -> str:
    """
    Contractor display name from apply-list row text.

    Rows often lead with badges (8時間以内, 1時間以内, 距離が近い) before 「○○さん」.
    """
    text = _normalize(list_text)
    tokens: list[str] = []
    for part in text.split():
        if re.match(r"\d{1,2}:\d{2}", part):
            break
        if not part or part.startswith("(") or "件" in part:
            continue
        if re.fullmatch(r"\d+", part):
            continue
        tokens.append(part)

    for part in tokens:
        if part.endswith("さん") and is_plausible_contractor_google_name(part):
            return part
    for part in tokens:
        if "さん" in part and is_plausible_contractor_google_name(part):
            return part
    for part in tokens:
        if is_plausible_contractor_google_name(part):
            return part
    return tokens[0] if tokens else text[:40]


def resolve_contractor_name(page, list_text: str) -> str:
    """Chat header when possible; otherwise parsed list row (never a time badge)."""
    list_name = contractor_name_hint(list_text)
    header = read_chat_header_name(page)
    if is_plausible_contractor_google_name(header):
        return header
    if is_plausible_contractor_google_name(list_name):
        return list_name
    return list_name or header or list_text[:40]


def parse_contacts_from_text(text: str) -> dict[str, Any]:
    text = text or ""
    phone = ""
    email = ""
    labeled_phone = re.search(r"電話[：:]\s*([0-9\-−]+)", text)
    if labeled_phone:
        phone = labeled_phone.group(1).replace("−", "-")
    labeled_mail = re.search(r"メール[：:]\s*(\S+@\S+)", text)
    if labeled_mail:
        email = labeled_mail.group(1).rstrip(".,)")

    phones = list(dict.fromkeys(m.replace("−", "-") for m in PHONE_RE.findall(text)))
    emails = list(dict.fromkeys(EMAIL_RE.findall(text)))

    if not phone and phones:
        phone = phones[0]
    if not email and emails:
        email = emails[0]

    return {
        "phone_number": phone,
        "email": email,
        "phones_found": phones,
        "emails_found": emails,
    }


def scroll_chat_messages(page, scroll_rounds: int = 10) -> None:
    """Scroll the chat column so lazy-loaded messages enter the DOM."""
    for sel in CHAT_SCROLL_SELECTORS:
        loc = page.locator(sel)
        if not loc.count():
            continue
        pane = loc.first
        try:
            if not pane.is_visible():
                continue
        except Exception:
            continue
        for step in range(scroll_rounds + 1):
            pane.evaluate(
                """(el, opts) => {
                  const max = Math.max(el.scrollHeight - el.clientHeight, 0);
                  const total = opts.total || 1;
                  const step = opts.step || 0;
                  el.scrollTop = total ? (max * step) / total : max;
                }""",
                {"step": step, "total": scroll_rounds},
            )
            page.wait_for_timeout(350)
        pane.evaluate("el => { el.scrollTop = 0; }")
        page.wait_for_timeout(200)
        return

    # Fallback: wheel on main chat area
    try:
        mid = page.locator("main, [class*='Conversation']").first
        if mid.count():
            for _ in range(scroll_rounds):
                mid.evaluate("el => { el.scrollTop += el.clientHeight * 0.85; }")
                page.wait_for_timeout(300)
    except Exception:
        pass


def collect_chat_blob(page) -> dict[str, Any]:
    scroll_chat_messages(page)
    raw = page.evaluate(CHAT_CONTENT_JS)
    if not isinstance(raw, dict):
        raw = {}
    text = raw.get("text") or ""
    hrefs = list(raw.get("hrefs") or [])
    if not text.strip():
        try:
            text = page.evaluate(
                """() => {
                  const mains = document.querySelectorAll(
                    '[class*="Chat"], [class*="Message"], [class*="Conversation"]'
                  );
                  return [...mains].map((e) => e.innerText || '').join('\\n');
                }"""
            )
        except Exception:
            text = ""
    profiles = []
    for h in hrefs:
        p = normalize_zehitomo_profile_url(h)
        if p and p not in profiles:
            profiles.append(p)
    contacts = parse_contacts_from_text(text)
    return {
        "chat_text": (text or "")[:12000],
        "chat_hrefs": hrefs[:50],
        "profile_urls": profiles,
        "other_website_url": extract_other_website_urls(str(text), hrefs),
        **contacts,
    }


def _profile_sidebar_visible(page) -> bool:
    try:
        if "activePage=proProfile" in (page.url or ""):
            return True
        return bool(page.evaluate(PROFILE_SIDEBAR_VISIBLE_JS))
    except Exception:
        return False


def _looks_like_japan_place(text: str) -> bool:
    t = _normalize(text)
    if not t or len(t) > 120:
        return False
    if JAPAN_PLACE_RE.match(t):
        return True
    return any(ch in t for ch in ("都", "道", "府", "県", "市", "区", "町", "村", "郡"))


def _playwright_click_chat_header(page, name_hint: str) -> bool:
    """Click contractor name in the center chat column (not the left list)."""
    list_box = None
    try:
        list_el = page.locator("[data-test-id='apply-list']")
        if list_el.count():
            list_box = list_el.first.bounding_box()
    except Exception:
        pass
    min_x = (list_box["x"] + list_box["width"] + 20) if list_box else 280

    names = [name_hint]
    base = (name_hint or "").replace("さん", "").strip()
    if base:
        names.extend([f"{base}さん", base])

    for label in names:
        if not label:
            continue
        loc = page.get_by_text(label, exact=True)
        for i in range(min(loc.count(), 8)):
            try:
                el = loc.nth(i)
                box = el.bounding_box()
                if not box or box["x"] < min_x or box["y"] > 200:
                    continue
                el.click(timeout=5000)
                return True
            except Exception:
                continue
    return False


def _log_extract(msg: str) -> None:
    print(f"[extract] {msg}", flush=True)


def open_profile_sidebar(page, name_hint: str) -> bool:
    """Click chat headline (contractor name) → right profile drawer."""
    _log_extract(f"open profile sidebar (hint={name_hint[:60]!r}) …")
    try:
        page.wait_for_function(
            "() => location.pathname.includes('/apply/')",
            timeout=20_000,
        )
    except Exception:
        pass
    page.wait_for_timeout(600)

    for _ in range(3):
        clicked = False
        try:
            clicked = bool(page.evaluate(CLICK_CHAT_HEADER_JS, name_hint))
        except Exception:
            clicked = False
        if not clicked:
            clicked = _playwright_click_chat_header(page, name_hint)

        if not clicked:
            for sel in CHAT_HEADER_SELECTORS:
                loc = page.locator(sel)
                if not loc.count():
                    continue
                try:
                    if loc.first.is_visible():
                        loc.first.click(timeout=5000)
                        clicked = True
                        break
                except Exception:
                    continue

        page.wait_for_timeout(1400)
        if _profile_sidebar_visible(page):
            _log_extract("profile sidebar opened")
            return True

    visible = _profile_sidebar_visible(page)
    if not visible:
        _log_extract("profile sidebar did not open")
    return visible


def extract_location_from_sidebar(page) -> str:
    try:
        page.locator(PRO_PROFILE_LOCATION_SELECTORS[0]).first.wait_for(
            state="visible",
            timeout=10_000,
        )
    except Exception:
        pass

    try:
        loc = page.evaluate(PRO_PROFILE_LOCATION_JS)
        loc = _normalize(str(loc or ""))
        if _looks_like_japan_place(loc):
            return loc
    except Exception:
        pass

    for sel in PRO_PROFILE_LOCATION_SELECTORS:
        loc_el = page.locator(sel)
        for i in range(min(loc_el.count(), 3)):
            try:
                t = _normalize(loc_el.nth(i).inner_text())
            except Exception:
                continue
            if _looks_like_japan_place(t):
                return t

    try:
        loc = page.evaluate(LOCATION_SIDEBAR_JS)
        loc = _normalize(str(loc or ""))
        if _looks_like_japan_place(loc):
            return loc
    except Exception:
        pass

    return ""


def close_profile_sidebar(page) -> None:
    for sel in (
        "a.close-button-icon",
        "[class*='close-button-pro-profile'] a",
        "div.request-profile a[ng-click*='handleChatClick']",
        "button[aria-label='Close']",
        "button[aria-label='閉じる']",
        "[class*='Drawer'] button[class*='Close']",
        "[class*='drawer'] button[class*='close']",
    ):
        btn = page.locator(sel)
        if not btn.count():
            continue
        try:
            if btn.first.is_visible():
                btn.first.click(timeout=2000)
                page.wait_for_timeout(500)
                return
        except Exception:
            continue
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    except Exception:
        pass


def scrape_open_contractor(
    page,
    list_text: str,
    *,
    profile_screenshot: str | None = None,
) -> dict[str, Any]:
    """Assumes chat view already open for selected list item."""
    page.wait_for_timeout(800)
    name = resolve_contractor_name(page, list_text)
    _log_extract(f"collect chat — name={name!r} url={page.url!r}")
    chat = collect_chat_blob(page)
    _log_extract(
        f"chat blob — phone={chat.get('phone_number')!r} email={chat.get('email')!r}"
    )

    sidebar_opened = open_profile_sidebar(page, name)
    location = ""
    if _profile_sidebar_visible(page):
        sidebar_opened = True
        page.wait_for_timeout(600)
        location = extract_location_from_sidebar(page)
        if profile_screenshot:
            try:
                page.screenshot(path=profile_screenshot, full_page=False)
            except Exception:
                pass
        close_profile_sidebar(page)

    return {
        "contractor_name": name,
        "location": location,
        "profile_sidebar_opened": sidebar_opened,
        **chat,
    }