# Locator discovery (for hardcoded / Camoufox scraper)

Playwright walks one combination from your options JSON, snapshots the DOM at each step, and writes markdown under `docs/locators/`.

## Prerequisites

1. Logged-in Chrome profile: `python login_profile.py alamin`
2. **Quit Chrome completely** (Cmd+Q) before running.
3. **No proxy** for discovery (direct connection). Optional `--proxy` only if you export `PROXY_URL` yourself.

## Command

```bash
conda activate zehitomo
cd /path/to/zehitomo_normal

# Full run: form + postal + contractor UI (default combination1, エアコンクリーニング)
python hardcoded/discover_locators.py --profile alamin

# Form only (faster)
python hardcoded/discover_locators.py --profile alamin --no-contractors

# Another combo / options file
python hardcoded/discover_locators.py \
  --profile hasan1 \
  --service エアコンクリーニング \
  --options combination_creation/Output/エアコンクリーニング_air-conditioner-cleaner.json \
  --combination combination2
```

**Do not use `--headless`** or **`--playwright-launch`** — those look like automation and Cloudflare blocks them.

Default mode starts **real Google Chrome** (like `login_profile.py`) and attaches Playwright over **CDP**, which usually passes Cloudflare.

Some modal steps show **two or more question titles** on one screen. After the first label, the script **scrolls** the modal to each lower title, selects the sheet match (e.g. **いない**) or the **first** option on that label, scrolls to **次へ**, then continues the combination.

If you still see “Sorry, you have been blocked”:

1. Cmd+Q all Chrome.
2. Run the command again (a Chrome window opens).
3. If the first page is a challenge, solve it manually in that window, then re-run.

## Post-postal captcha (Chrome CDP)

After **プロを見る**, Cloudflare/Turnstile often appears on **Chrome CDP** even when the questionnaire worked. Discovery then writes `99-postal-captcha.md` and stops.

**Workaround: Camoufox** (stealth Firefox, separate profile):

```bash
pip install 'camoufox[geoip]>=0.5.9'

# One-time browser binary (not the pip package — downloads from GitHub)
python hardcoded/install_camoufox_browser.py
# or: python -m camoufox fetch

# If you get **403 rate limit exceeded** from api.github.com:
#   export GITHUB_TOKEN=ghp_xxxx   # add to .env works too
#   python -m camoufox fetch

# One-time login (Firefox window, not Chrome)
python hardcoded/login_camoufox.py alamin

# Full discovery on Camoufox
python hardcoded/discover_locators.py --profile alamin --combination combination1 --camoufox
```

Profile path: `profiles/alamin_camoufox/` (not `profiles/alamin/`).

Use **`--profile tasnia1`** (same name as `login_camoufox.py`) — do **not** pass `tasnia1_camoufox` or you would get a second empty profile folder.

Camoufox uses `disable_coop=True` and humanized cursor movement to interact with Turnstile if needed. After **新しく依頼を出す**, the script waits **60s** (`--gate-wait`) like the production agent (`wait_one_minute` in `app/services/tools.py`).

Manual attach (optional):

```bash
# Terminal 1 — start Chrome yourself (replace path/profile)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir="$PWD/profiles/alamin" \
  --remote-debugging-port=9222

# Terminal 2
python hardcoded/discover_locators.py --profile alamin --attach-cdp 9222
```

## Contractor list (after request page loads)

When the left column shows **プロのご提案一覧** (`apply-list`):

```bash
python hardcoded/explore_contractors.py \
  --profile tasnia1 \
  --request-url 'https://www.zehitomo.com/request/YOUR_REQUEST_ID' \
  --hold-minutes 60
```

- Clicks **each** `react-apply-list-item` (dismisses **はじめる** / coach overlays first).
- Scrolls chat, extracts **phone / email** (regex + `電話：` / `メール：` labels).
- Clicks **chat header** (contractor name) → right drawer → **location** (above クチコミ).
- **Google** (default): same **Camoufox** window as Zehitomo (`{name} ゼヒトモ`). Sign in at google.co.jp once in that profile if needed.
- Captcha pause: `--google-wait-captcha`
- Optional Chrome for Google only: `--google-chrome` + `python login_profile.py tasnia1`
- Skip Google: `--no-google-profile`
- Saves → `output/contractor_probe_*.json` (`app/services/contractor_extract.py`).
- Keeps the **same browser** on the request page for **60 minutes** (do not close the window).
- Omit `--request-url` to reuse the URL from the latest `04-contractor-ui.md`.

## Output

| File | Content |
|------|---------|
| `README.md` | Index of this run |
| `00-known-selectors.md` | Baseline selectors from `zehitomo_combination.py` |
| `01-service-page.md` | Landing URL snapshot |
| `02-step-NN-*.md` | Per questionnaire answer |
| `03-post-form-gates.md` | After 「プロを見る」, duplicate-request buttons |
| `04-contractor-ui.md` | List area after wait |
| `05-contractor-chat.md` | After clicking first contractor (best-effort) |
| `99-cloudflare-blocked.md` | Run stopped at CF block |
| `screenshots/*.png` | Matching PNGs |

Each markdown table lists `data-test-id`, visible text, and suggested Playwright locators.

## Next step

Use these files to implement `app/services/form_flow.py` and a non-LLM `scrape_one` that reuses the same `run()` loop in `scraper.py`.