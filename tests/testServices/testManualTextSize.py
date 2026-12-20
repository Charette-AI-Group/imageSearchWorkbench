"""Tests for the size of the manual's text, as the reader last chose it."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import manualTextSize, settingsService


def testTheManualStartsLargerThanTheAppsLabels(qapp) -> None:
    assert manualTextSize.loadTextSize() == appConfig.manualTextSize
    assert appConfig.manualTextSize >= qapp.font().pointSizeF() + 3


def testTheSizeChosenIsRemembered() -> None:
    manualTextSize.saveTextSize(17)
    assert manualTextSize.loadTextSize() == 17


def testTheSizeStaysInRange() -> None:
    smallest, largest = appConfig.manualTextSizeRange
    assert manualTextSize.stepped(largest, 1) == largest
    assert manualTextSize.stepped(smallest, -1) == smallest
    manualTextSize.saveTextSize(400)
    assert manualTextSize.loadTextSize() == largest


def testAnUnreadableSavedSizeFallsBackToTheDefault() -> None:
    settingsService.writeValue(manualTextSize.settingsKey, "huge")
    assert manualTextSize.loadTextSize() == appConfig.manualTextSize
