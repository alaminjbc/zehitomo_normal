# Hardcoded scrape — implementation plan (from repo knowledge)

Use this with per-step markdown from a **successful** `discover_locators.py` run.

## Phase 1 — Questionnaire (reuse `zehitomo_combination.py`)

| Step | Action | Locator source |
|------|--------|----------------|
| Open service URL | `page.goto(service_url)` | options `service_url` |
| Hero entry (e.g. 戸建) | `click_page_entry_option` | `PAGE_ENTRY_SEL` + `ENTRY_BUTTON_TEXT_SEL` |
| Open modal | CTA click if no modal | `CTA_SEL`, `MODAL_SEL` |
| Each answer | `choose_option` by text | radio/checkbox/entry buttons in modal |
| Next | click if not entry-button | `NEXT_SEL` |
| Postal | fill + submit | `ADDRESS_INPUT_SEL`, `button:has-text('プロを見る')` |

Input: `combination["steps"]` as ordered `select` strings (from `script1.py` output).

## Phase 2 — Gates (from `prompt.py`)

| Condition | Action |
|-----------|--------|
| 「前回の依頼…」 / 「新しく依頼を出す」 | Click **新しく依頼を出す**, wait ~60s |
| LINE + email modal | Pause for human (VNC), not captcha |
| Full-page Cloudflare | Raise `CaptchaDetected` (exit 2) |

Discovery run should record real `data-test-id` on gate buttons if present.

## Phase 3 — Contractors (today: agent vision only)

Agent loop (to replace with selectors from `04` / `05` MD):

1. Left list → click contractor name
2. Chat opens → click name in header → details / location
3. `extract_current_contractor` → `CHAT_CONTENT_JS` in `app/services/browser.py`
4. `find_url_to_access_to_contractor` → `lookup_zehitomo_profile_url`

Structured output: `ScrapingResult` / `Contractor` in `app/models.py`.

## Phase 4 — Wire into existing orchestration

Keep unchanged:

- `app/main.py`, `scraper.run()` loop
- `output.json`, `zehitomo_main.csv`, `profile_status`, `run_rotate.sh`
- `done.already_scraped`, captcha handling

Replace only `scrape_one()` body: Playwright/Camoufox instead of `browser_use.Agent`.

## Camoufox note

Profiles under `profiles/` are **Chrome** user-data dirs. Camoufox (Firefox) needs separate login storage unless you stay on Playwright+Chrome first, then switch engine later.