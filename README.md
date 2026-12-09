# zehitomo_new

## Two scrape paths

| Path | Folder / entry | Profile |
|------|----------------|---------|
| **Hardcoded** (Playwright / Camoufox, selectors) | [`hardcoded/`](hardcoded/README.md) | `profiles/<name>_camoufox/` |
| **Agentic** (browser-use + LLM) | `python -m app.main` | `profiles/<name>/` (Chrome) |

Hardcoded commands:

```bash
python hardcoded/login_camoufox.py tasnia1
python hardcoded/discover_locators.py --profile tasnia1 --combination combination1 --camoufox
python hardcoded/explore_contractors.py --profile tasnia1 --request-url 'https://www.zehitomo.com/request/...'
```

Legacy `scripts/*` paths still work (thin shims into `hardcoded/`).

Agent:

```bash
python login_profile.py tasnia1
python -m app.main tasnia1
```