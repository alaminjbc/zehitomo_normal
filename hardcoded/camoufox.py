"""
Stealth Firefox (Camoufox) for Zehitomo flows where Chrome trips post-postal captcha.

Profiles are separate from Chrome CDP dirs: ``profiles/<name>_camoufox/``.
Log in once: ``python hardcoded/login_camoufox.py <profile>``
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from app.config import PROFILES_ROOT, ROOT

_CAMOUFOX_LAUNCHER_DIR = Path(__file__).resolve().parent
_CAMOUFOX_LAUNCHER_FILE = Path(__file__).resolve()


def _import_camoufox_pip_module(dotted: str):
    """
    Import the pip ``camoufox`` package.

    ``hardcoded/camoufox.py`` shadows it when ``hardcoded/`` is on ``sys.path``
    (e.g. ``python hardcoded/login_camoufox.py``).
    """
    import importlib

    stale = sys.modules.get("camoufox")
    if stale is not None and not getattr(stale, "__path__", None):
        del sys.modules["camoufox"]
    for key in list(sys.modules):
        if key == "camoufox" or key.startswith("camoufox."):
            mod = sys.modules.get(key)
            if mod is None:
                continue
            mod_file = getattr(mod, "__file__", "") or ""
            if mod_file and Path(mod_file).resolve() == _CAMOUFOX_LAUNCHER_FILE:
                del sys.modules[key]

    launcher = str(_CAMOUFOX_LAUNCHER_DIR)
    filtered = [
        p
        for p in sys.path
        if p and os.path.normpath(p) != os.path.normpath(launcher)
    ]
    old_path = sys.path
    sys.path = filtered
    try:
        return importlib.import_module(dotted)
    except ImportError as e:
        raise ImportError(
            "Camoufox is not installed. Run: pip install 'camoufox[geoip]>=0.5.9'"
        ) from e
    finally:
        sys.path = old_path


PROFILE_IN_USE_HELP = """
This Camoufox profile is already open in another window.

1) Find the terminal running explore_contractors / discover_locators (60‑min hold).
2) Press **Ctrl+C** there.
3) **Quit Camoufox** completely (Cmd+Q on the browser window).
4) Run your command again.
"""

GITHUB_FETCH_HELP = """
Camoufox browser binary is not installed (or GitHub blocked the download).

1) Install the browser (one time):

     python -m camoufox fetch

2) If you see **403 rate limit exceeded** on api.github.com, either wait ~1 hour OR:

     export GITHUB_TOKEN=ghp_xxxx   # public repo read is enough; no scopes required
     python -m camoufox fetch

   (You can add GITHUB_TOKEN to the project .env file.)

3) Then log in:

     python hardcoded/login_camoufox.py <profile>
"""


def _load_github_token_from_env_file() -> None:
    if os.getenv("GITHUB_TOKEN"):
        return
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("GITHUB_TOKEN="):
            _, _, val = line.partition("=")
            val = val.strip().strip('"').strip("'")
            if val:
                os.environ["GITHUB_TOKEN"] = val
            break


def ensure_camoufox_browser(*, auto_fetch: bool = True) -> Path:
    """
    Ensure the Camoufox *browser binary* is on disk (separate from pip install).

    First launch used to call GitHub from inside Playwright and fail opaque on 403.
    """
    pkgman = _import_camoufox_pip_module("camoufox.pkgman")
    CamoufoxNotInstalled = pkgman.CamoufoxNotInstalled
    camoufox_path = pkgman.camoufox_path

    _load_github_token_from_env_file()

    try:
        return camoufox_path(download_if_missing=False)
    except CamoufoxNotInstalled:
        if not auto_fetch:
            raise RuntimeError(GITHUB_FETCH_HELP.strip()) from None
    except Exception:
        if not auto_fetch:
            raise

    print("Camoufox browser not found — running: python -m camoufox fetch")
    if not os.getenv("GITHUB_TOKEN"):
        print(
            "No GITHUB_TOKEN set. If fetch fails with 403 rate limit, add a token "
            "to .env or export GITHUB_TOKEN, then re-run fetch.\n"
        )
    try:
        subprocess.run(
            [sys.executable, "-m", "camoufox", "fetch"],
            check=True,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(GITHUB_FETCH_HELP.strip()) from e

    try:
        return camoufox_path(download_if_missing=False)
    except Exception as e:
        raise RuntimeError(GITHUB_FETCH_HELP.strip()) from e


def normalize_camoufox_profile_name(name: str) -> str:
    """``tasnia1`` and ``tasnia1_camoufox`` → same storage name ``tasnia1``."""
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_") or "profile"
    if safe.endswith("_camoufox"):
        safe = safe[: -len("_camoufox")]
    return safe


def camoufox_profile_path(name: str) -> Path:
    return PROFILES_ROOT / f"{normalize_camoufox_profile_name(name)}_camoufox"


def _default_os() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    return "windows"


@dataclass
class CamoufoxLaunch:
    profile_dir: Path
    manager: Any
    context: Any

    def close(self) -> None:
        try:
            self.manager.__exit__(None, None, None)
        except Exception:
            pass


@contextmanager
def camoufox_persistent(
    profile_name: str,
    *,
    headless: bool = False,
    proxy: dict[str, str] | None = None,
) -> Iterator[tuple[Any, Any]]:
    """
    Yield ``(browser_context, page)``. Uses Playwright Firefox persistent profile.
    """
    Camoufox = _import_camoufox_pip_module("camoufox.sync_api").Camoufox

    ensure_camoufox_browser(auto_fetch=True)

    profile_dir = camoufox_profile_path(profile_name)
    profile_dir.mkdir(parents=True, exist_ok=True)

    launch_kw: dict[str, Any] = {
        "persistent_context": True,
        "user_data_dir": str(profile_dir),
        "locale": "ja-JP",
        "os": _default_os(),
        "headless": headless,
        # Turnstile / cross-origin challenge iframes (postal submit)
        "disable_coop": True,
        "i_know_what_im_doing": True,
        "humanize": 1.2,
        "window": (1440, 900),
    }
    if proxy:
        launch_kw["proxy"] = proxy

    lock = profile_dir / ".parentlock"
    if lock.is_file():
        try:
            probe = subprocess.run(
                ["lsof", str(lock)],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if probe.returncode == 0 and probe.stdout.strip():
                raise RuntimeError(PROFILE_IN_USE_HELP.strip())
        except RuntimeError:
            raise
        except Exception:
            pass

    manager = Camoufox(**launch_kw)
    try:
        context = manager.__enter__()
    except Exception as e:
        err = str(e).lower()
        if "rate limit" in err or "403" in err:
            raise RuntimeError(GITHUB_FETCH_HELP.strip()) from e
        if "failed to launch" in err and lock.is_file():
            raise RuntimeError(PROFILE_IN_USE_HELP.strip()) from e
        raise
    try:
        page = context.pages[0] if context.pages else context.new_page()
        print(f"Camoufox profile: {profile_dir.resolve()}")
        yield context, page
    finally:
        manager.__exit__(None, None, None)


def copy_cookies(source_context: Any, target_context: Any, url: str) -> int:
    """Copy session cookies from Chrome (or any PW context) into Camoufox."""
    try:
        cookies = source_context.cookies([url, "https://www.zehitomo.com"])
    except Exception:
        cookies = source_context.cookies()
    if not cookies:
        return 0
    target_context.add_cookies(cookies)
    return len(cookies)