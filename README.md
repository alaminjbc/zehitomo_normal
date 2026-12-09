# zehitomo_normal

Hardcoded Zehitomo contractor scraper (Playwright / Camoufox + optional Chrome for Google).

## Quick start

```bash
pip install -r requirements.txt
python -m camoufox fetch   # once, for Camoufox browser binary

python hardcoded/login_camoufox.py hasan2
python combination_creation/ui_server.py   # http://127.0.0.1:8765
```

Or batch via rotate config:

```bash
./scripts/run_rotate.sh
python -m hardcoded hasan2_camoufox --service エアコンクリーニング --combination combination1 \
  --options combination_creation/Output/エアコンクリーニング_air-conditioner-cleaner.json
```

## Layout

| Path | Role |
|------|------|
| [`hardcoded/`](hardcoded/README.md) | Form flow, contractors, Google lookup, runner (`python -m hardcoded`) |
| `combination_creation/` | Options JSON UI + xlsx → JSON |
| `scripts/` | `run_rotate.sh`, `rotate_config.json`, profile rotation |
| `app/` | Shared config, models, Chrome CDP helpers (`browser.py`), sheet/drive/output |

Optional: `python login_profile.py <name>` for Chrome profiles when `google_chrome: true`.

Legacy `scripts/*` shims (`login_camoufox.py`, `explore_contractors.py`, …) call into `hardcoded/`.