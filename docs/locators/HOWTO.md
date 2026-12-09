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
python scripts/discover_locators.py --profile alamin

# Form only (faster)
python scripts/discover_locators.py --profile alamin --no-contractors

# Another combo / options file
python scripts/discover_locators.py \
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

Manual attach (optional):

```bash
# Terminal 1 — start Chrome yourself (replace path/profile)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir="$PWD/profiles/alamin" \
  --remote-debugging-port=9222

# Terminal 2
python scripts/discover_locators.py --profile alamin --attach-cdp 9222
```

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