# Hardcoded scrape (Playwright / Camoufox)

This folder holds the **selector-based** Zehitomo pipeline. It is separate from the
**agentic** path (`python -m app.main`, browser-use, `app/services/tools.py`).

## Layout

| Path | Role |
|------|------|
| `discover_locators.py` | Walk one combination → `docs/locators/*.md` |
| `explore_contractors.py` | Probe request page: chat, location, Google profile URL |
| `contractor_extract.py` | Chat scroll, phone/email, pro profile side sheet |
| `camoufox.py` | Stealth Firefox profiles (`profiles/<name>_camoufox/`) |
| `google_lookup.py` | Sync Google search → `zehitomo.com/profile/...` |
| `login_camoufox.py` | One-time Zehitomo (+ optional Google) login in Camoufox |
| `install_camoufox_browser.py` | `python -m camoufox fetch` wrapper |
| `pipeline.py` | Production form → contractor list (no locator docs) |
| `runner.py` | One batch run → `output.json` + CSV (used by rotate) |

Shared with the agent (still under `app/services/`): `browser.py` (Chrome CDP, async
Google, `CHAT_CONTENT_JS`), `urls.py`, `options.py`, `config.py`.

Outputs: `docs/locators/`, `output/contractor_probe_*.json`.

## Commands (from repo root)

```bash
# Google profile URL only (Chrome vs Camoufox)
python hardcoded/test_google_search.py --browser chrome --profile tasnia1 "業者名さん"
python hardcoded/login_camoufox.py tasnia1
python hardcoded/discover_locators.py --profile tasnia1 --combination combination1 --camoufox
python hardcoded/explore_contractors.py --profile tasnia1 \
  --request-url 'https://www.zehitomo.com/request/...' --hold-minutes 0
```

Legacy paths under `scripts/` and `app/services/camoufox_browser.py` are thin
wrappers that call into this package.

## UI + profile rotation (hardcoded engine)

### One-time setup (accounts)

```bash
# Zehitomo + optional Google in Camoufox (per account)
python hardcoded/login_camoufox.py tasnia1
# or: python -m hardcoded.login_camoufox tasnia1

# Google profile URLs in real Chrome (recommended when google_chrome: true)
python login_profile.py tasnia1
```

Put every Camoufox account in `scripts/rotate_config.json` → `"profiles"` (e.g.
`tasnia1_camoufox`, `hasan2_camoufox`). Postal captcha cooldowns land in
`scripts/profile_status.json`.

### Run from the UI

```bash
cd /path/to/zehitomo_normal
python combination_creation/ui_server.py
```

Open **http://127.0.0.1:8765** (optional: `UI_PORT`, `UI_HOST`).

| Step | Action |
|------|--------|
| 1 | **Upload** `.xlsx` / `.csv` (row 1 = service URL) → **Create combinations** |
| 2 | Writes `combination_creation/Output/<service>_….json` and updates `scripts/rotate_config.json` (`service`, `options`) |
| 3 | **Run scraper** → `./scripts/run_rotate.sh` → `python -m hardcoded …` per pending `combinationN` |

Ctrl+C in the UI terminal stops the server and the scrape it started. Logs:
`logs/rotate_*.log`.

### `rotate_config.json` (hardcoded defaults)

| Field | Typical value |
|-------|----------------|
| `"engine"` | `"hardcoded"` |
| `"profiles"` | `["tasnia1_camoufox", …]` |
| `"options"` | path set by the UI after upload |
| `"zehitomo_browser"` | `"chrome"` — **recommended** (one Chrome session like agent); `"camoufox"` for postal stealth |
| `"google_chrome"` | Only with `camoufox`: separate Chrome tab for Google (`login_profile.py` required) |
| `"google_wait_captcha"` | `false` — on Google `/sorry`, leave profile URL blank and continue |
| `"gate_wait"` | `60` |

Set `"engine": "agent"` to use the browser-use scraper (`python -m app.main`).

### Same as the UI (manual CLI)

```bash
./scripts/run_rotate.sh
```

Single combination (what rotate runs per job):

```bash
python -m hardcoded tasnia1_camoufox \
  --service エアコンクリーニング \
  --combination combination1 \
  --options combination_creation/Output/エアコンクリーニング_air-conditioner-cleaner.json \
  --google-chrome
```

## Agent flow (unchanged)

```bash
python login_profile.py tasnia1
python -m app.main tasnia1
```