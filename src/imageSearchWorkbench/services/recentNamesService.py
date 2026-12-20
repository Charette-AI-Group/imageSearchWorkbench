"""The names last searched for in File Name Contains, for its Recent button.

Kept apart from the saved search parameters: they are a list to pick from, not
part of any one search. The latest comes first; a name searched again moves to
the front rather than being listed twice, case ignored, as matching ignores it.
"""

from __future__ import annotations

import json
import logging

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import settingsService

logger = logging.getLogger(__name__)

settingsKey = "search/recentFileNames"


def withNameFirst(names: list[str], name: str, limit: int) -> list[str]:
    """`names` with `name` at the front, no other spelling of it, and at most `limit` long."""
    name = name.strip()
    if not name:
        return names[:limit]
    others = [other for other in names if other.casefold() != name.casefold()]
    return [name, *others][:limit]


def loadRecentNames() -> list[str]:
    stored = settingsService.openSettings().value(settingsKey, "")
    if not stored:
        return []
    try:
        names = json.loads(str(stored))
    except ValueError:
        logger.warning("Saved recent file names are unreadable; starting fresh")
        return []
    if not isinstance(names, list):
        return []
    return [name for name in names if isinstance(name, str) and name.strip()]


def rememberName(name: str) -> list[str]:
    """Put `name` first among the recent names and keep them; returns the list now."""
    names = withNameFirst(loadRecentNames(), name, appConfig.recentFileNames)
    settingsService.writeValue(settingsKey, json.dumps(names))
    return names
