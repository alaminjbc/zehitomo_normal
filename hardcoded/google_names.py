"""Pick contractor names safe for Google (avoid list-row time labels)."""

from __future__ import annotations

import re

_BAD_GOOGLE_NAME = re.compile(
    r"(日以内|時間以内|以内返信|件の|見積|^\d|可能な限り|戸建|家庭用|駐車場|距離が近い)"
)


def is_plausible_contractor_google_name(name: str) -> bool:
    text = " ".join((name or "").split()).strip()
    if len(text) < 2:
        return False
    if _BAD_GOOGLE_NAME.search(text):
        return False
    if text.endswith("以内") and "さん" not in text:
        return False
    return True