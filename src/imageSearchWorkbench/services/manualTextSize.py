"""The size of the manual's text, as the reader last chose it."""

from __future__ import annotations

import logging

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import settingsService

logger = logging.getLogger(__name__)

settingsKey = "manual/textSize"


def clamped(size: int) -> int:
    smallest, largest = appConfig.manualTextSizeRange
    return max(smallest, min(largest, size))


def stepped(size: int, steps: int) -> int:
    """`size` made larger (steps > 0) or smaller by whole points, kept in range."""
    return clamped(size + steps)


def loadTextSize() -> int:
    stored = settingsService.openSettings().value(settingsKey, appConfig.manualTextSize)
    try:
        return clamped(int(stored))
    except (TypeError, ValueError):
        logger.warning("Saved manual text size %r is unreadable; using the default", stored)
        return appConfig.manualTextSize


def saveTextSize(size: int) -> None:
    settingsService.writeValue(settingsKey, clamped(size))
