"""Batch runner for hardcoded scrape (mirrors ``app.services.scraper.run``)."""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from app.config import (
    MAIN_SHEET,
    PAUSE_BETWEEN,
    PROFILE_STATUS_FILE,
    apply_path_overrides,
    resolve_path,
)
from app.services.done import already_scraped, save_key
from app.services.drive import sync_scrape_artifacts
from app.services.options import (
    absolute_service_url,
    list_combinations,
    load_options,
)
from app.services.profile_status import mark_captcha, mark_success
from app.services.output_store import (
    CAPTCHA_EXIT_CODE,
    load_combinations_done,
    write_output,
)
from app.services.sheet import append_contractors

from hardcoded.pipeline import (
    CaptchaDetected,
    CombinationFlowError,
    scrape_combination_camoufox,
    scrape_combination_chrome,
)


def _mentions_captcha(exc: BaseException) -> bool:
    return "CAPTCHA" in str(exc).upper() or "captcha" in str(exc).lower()


def _log_captcha_detected_switch(
    *,
    profile: str,
    combination_id: str,
    detail: str,
) -> None:
    bar = "=" * 60
    print(f"\n{bar}")
    print("CAPTCHA DETECTED on postal / Cloudflare step")
    print(f"  Account (blocked) : {profile}")
    print(f"  Combination       : {combination_id} (same combo will retry)")
    print(f"  Reason            : {detail}")
    print("  Action            : mark account on cooldown → switch to next account")
    print(bar + "\n")


def run(
    *,
    profile: str,
    service_name: str,
    combination_keys: list[str] | None,
    limit: int | None,
    options_path: Path,
    output: Path,
    sheet_path: Path | None = None,
    profile_status_path: Path | None = None,
    rerun: bool = False,
    gate_wait: int = 60,
    list_wait: int = 0,
    google_wait_captcha: bool = False,
    google_pause_seconds: float = 25.0,
    google_chrome: bool = False,
    zehitomo_browser: str = "camoufox",
    interactive_login: bool = True,
) -> int:
    apply_path_overrides(
        options=options_path,
        output=output,
        sheet=sheet_path,
        profile_status=profile_status_path,
    )
    sheet = resolve_path(sheet_path, MAIN_SHEET)
    status_path = resolve_path(profile_status_path, PROFILE_STATUS_FILE)

    options = load_options(options_path)
    if service_name not in options:
        available = ", ".join(sorted(options.keys()))
        raise KeyError(
            f"Service '{service_name}' not in options file.\nAvailable: {available}"
        )

    service_data = options[service_name]
    service_url = absolute_service_url(service_data.get("service_url", ""))
    all_combos = list_combinations(service_data)
    if not all_combos:
        raise ValueError(f"No combinations under service '{service_name}'")

    if combination_keys:
        wanted = set(combination_keys)
        selected = [(k, v) for k, v in all_combos if k in wanted]
        missing = wanted - {k for k, _ in selected}
        if missing:
            raise KeyError(
                f"Unknown combination keys: {', '.join(sorted(missing))}"
            )
    else:
        selected = all_combos

    if limit is not None:
        selected = selected[: max(0, limit)]

    combinations_done = load_combinations_done(output, service_name)
    if not rerun and combinations_done:
        before = len(selected)
        selected = [
            (k, v)
            for k, v in selected
            if not already_scraped(
                combinations_done, k, str(v.get("postal_code") or "")
            )
        ]
        skipped = before - len(selected)
        if skipped:
            print(
                f"Skipping {skipped} combination(s) already in {output.name}"
            )

    if not selected:
        print(f"Nothing left to scrape for '{service_name}'")
        return 0

    z_browser = (zehitomo_browser or "camoufox").strip().lower()
    if z_browser not in ("camoufox", "chrome"):
        raise ValueError("zehitomo_browser must be camoufox or chrome")
    print(f"Engine      : hardcoded ({z_browser})")
    print(f"Profile     : {profile}")
    print(f"Options     : {options_path.resolve()}")
    print(f"Service     : {service_name}")
    print(f"Service URL : {service_url}")
    print(f"Combinations: {[k for k, _ in selected]}")
    print(f"Output      : {output.resolve()}")
    print(f"Gate wait   : {gate_wait}s")
    if z_browser == "chrome":
        print("Google      : same Chrome window (agent-style)")
    else:
        print(f"Google      : wait_captcha={google_wait_captcha} chrome={google_chrome}")
    print()

    total = len(selected)

    for index, (combo_id, combo) in enumerate(selected, start=1):
        print("=" * 60)
        print(f"{combo_id} ({index}/{total})")
        print("=" * 60)
        try:
            if z_browser == "chrome":
                result = scrape_combination_chrome(
                    profile,
                    service_name=service_name,
                    service_url=service_url,
                    combination_id=combo_id,
                    combo=combo,
                    gate_wait=gate_wait,
                    list_wait=list_wait,
                    google_pause_seconds=google_pause_seconds,
                    interactive_login=interactive_login,
                )
            else:
                result = scrape_combination_camoufox(
                    profile,
                    service_name=service_name,
                    service_url=service_url,
                    combination_id=combo_id,
                    combo=combo,
                    gate_wait=gate_wait,
                    list_wait=list_wait,
                    google_wait_captcha=google_wait_captcha,
                    google_pause_seconds=google_pause_seconds,
                    google_chrome=google_chrome,
                    interactive_login=interactive_login,
                )
        except CaptchaDetected as e:
            _log_captcha_detected_switch(
                profile=profile,
                combination_id=combo_id,
                detail=str(e),
            )
            mark_captcha(
                profile,
                service=service_name,
                combination_id=combo_id,
                path=status_path,
            )
            return CAPTCHA_EXIT_CODE
        except CombinationFlowError as e:
            print(f"{combo_id} flow error: {e}")
            if _mentions_captcha(e):
                _log_captcha_detected_switch(
                    profile=profile,
                    combination_id=combo_id,
                    detail=str(e),
                )
                mark_captcha(
                    profile,
                    service=service_name,
                    combination_id=combo_id,
                    path=status_path,
                )
                return CAPTCHA_EXIT_CODE
            if index < total:
                time.sleep(PAUSE_BETWEEN)
            continue
        except Exception as e:
            print(f"{combo_id} failed: {type(e).__name__}: {e}")
            if _mentions_captcha(e):
                _log_captcha_detected_switch(
                    profile=profile,
                    combination_id=combo_id,
                    detail=str(e),
                )
                mark_captcha(
                    profile,
                    service=service_name,
                    combination_id=combo_id,
                    path=status_path,
                )
                return CAPTCHA_EXIT_CODE
            if index < total:
                time.sleep(PAUSE_BETWEEN)
            continue

        if result is None:
            print(f"{combo_id} failed: scrape returned no result")
            if index < total:
                time.sleep(PAUSE_BETWEEN)
            continue

        data = result.model_dump(mode="json", exclude_none=True)
        finished_at = datetime.now(timezone.utc).isoformat()
        postal = str(combo.get("postal_code") or data.get("postal_code") or "")
        done_key = save_key(combinations_done, combo_id, postal)
        combinations_done[done_key] = {
            "combination_id": combo_id,
            "steps": combo.get("steps") or [],
            "postal_code": postal,
            "finished_at": finished_at,
            "profile": profile,
            "extracted_contractors": data["contractors"],
            "llm_cost": {
                "cost_usd": 0.0,
                "cost_source": "hardcoded",
            },
        }
        write_output(
            output,
            profile=profile,
            service_name=service_name,
            service_url=service_url,
            options_path=options_path,
            combinations_done=combinations_done,
        )
        added = append_contractors(
            data["contractors"],
            service_name=service_name,
            combination_id=combo_id,
            profile=profile,
            finished_at=finished_at,
            sheet_path=sheet,
        )
        mark_success(profile, path=status_path)
        sync_scrape_artifacts(output=output, options=options_path, sheet=sheet)
        print(
            f"Saved {combo_id}: {len(data['contractors'])} contractors, "
            f"{added} new row(s) → {sheet.resolve()}"
        )
        if index < total:
            time.sleep(PAUSE_BETWEEN)

    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Hardcoded Zehitomo scrape (Camoufox + selectors)."
    )
    parser.add_argument(
        "profile",
        help="Profile name (e.g. tasnia1 or tasnia1_camoufox)",
    )
    parser.add_argument("--service", default="エアコンクリーニング")
    parser.add_argument("--combination", action="append", dest="combinations")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--options", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--sheet", default=None)
    parser.add_argument("--profile-status", default=None)
    parser.add_argument("--rerun", action="store_true")
    parser.add_argument("--gate-wait", type=int, default=60)
    parser.add_argument("--list-wait", type=int, default=0)
    parser.add_argument("--google-wait-captcha", action="store_true")
    parser.add_argument("--google-pause-seconds", type=float, default=25.0)
    parser.add_argument(
        "--google-chrome",
        action="store_true",
        help="With Camoufox Zehitomo: Google in separate Chrome CDP tab",
    )
    parser.add_argument(
        "--zehitomo-browser",
        choices=("camoufox", "chrome"),
        default="camoufox",
        help="chrome = one Chrome profile for form+Google (like agent scraper)",
    )
    parser.add_argument(
        "--non-interactive-login",
        action="store_true",
        help="Fail on login gate instead of prompting",
    )
    args = parser.parse_args(argv)

    from app.config import OPTIONS_FILE, OUTPUT_FILE

    options_path = Path(args.options or OPTIONS_FILE)
    output = Path(args.output or OUTPUT_FILE)

    return run(
        profile=args.profile,
        service_name=args.service,
        combination_keys=args.combinations,
        limit=args.limit,
        options_path=options_path,
        output=output,
        sheet_path=Path(args.sheet) if args.sheet else None,
        profile_status_path=Path(args.profile_status) if args.profile_status else None,
        rerun=args.rerun,
        gate_wait=args.gate_wait,
        list_wait=args.list_wait,
        google_wait_captcha=bool(args.google_wait_captcha),
        google_pause_seconds=args.google_pause_seconds,
        google_chrome=bool(args.google_chrome),
        zehitomo_browser=str(args.zehitomo_browser),
        interactive_login=not args.non_interactive_login,
    )


if __name__ == "__main__":
    sys.exit(main())