"""Read/write output.json without pulling in the agent scraper."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Exit code used by rotation scripts when postal-code captcha blocks a profile.
CAPTCHA_EXIT_CODE = 2


def load_output_document(output: Path) -> dict[str, Any]:
    """Load output.json, migrating the old single-service shape if needed."""
    empty: dict[str, Any] = {"options_file": "", "services": {}}
    if not output.exists() or output.stat().st_size == 0:
        return empty
    try:
        data = json.loads(output.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return empty
    if not isinstance(data, dict):
        return empty

    services = data.get("services")
    if isinstance(services, dict):
        return {
            "options_file": str(data.get("options_file") or ""),
            "services": services,
        }

    legacy_service = data.get("service")
    if legacy_service:
        return {
            "options_file": str(data.get("options_file") or ""),
            "services": {
                str(legacy_service): {
                    "service_url": data.get("service_url", ""),
                    "last_profile": data.get("profile", ""),
                    "combinations_done": data.get("combinations_done") or {},
                }
            },
        }
    return empty


def load_combinations_done(output: Path, service_name: str) -> dict[str, Any]:
    """Combinations already finished for this service (other services kept intact)."""
    doc = load_output_document(output)
    service_block = doc.get("services", {}).get(service_name) or {}
    done = service_block.get("combinations_done") or {}
    return done if isinstance(done, dict) else {}


def write_output(
    output: Path,
    *,
    profile: str,
    service_name: str,
    service_url: str,
    options_path: Path,
    combinations_done: dict[str, Any],
) -> None:
    """Merge this service into output.json without wiping other services."""
    doc = load_output_document(output)
    services = doc.setdefault("services", {})
    services[service_name] = {
        "service_url": service_url,
        "last_profile": profile,
        "combinations_done": combinations_done,
    }
    payload = {
        "options_file": str(options_path),
        "services": services,
    }
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )