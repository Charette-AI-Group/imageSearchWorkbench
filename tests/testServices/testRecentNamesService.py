"""Tests for the names remembered for File Name Contains' Recent button."""

from __future__ import annotations

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services import recentNamesService as service
from imageSearchWorkbench.services import settingsService


def testTheLatestNameComesFirst() -> None:
    assert service.withNameFirst(["Andy", "Gray"], "Louise", 10) == ["Louise", "Andy", "Gray"]


def testANameSearchedAgainMovesToTheFrontInItsNewSpelling() -> None:
    assert service.withNameFirst(["Andy", "gray", "Beach"], "Gray", 10) == [
        "Gray", "Andy", "Beach"]


def testTheListIsCutAtTheLimit() -> None:
    assert service.withNameFirst(["a", "b", "c"], "d", 3) == ["d", "a", "b"]


def testAnEmptyNameIsNotRemembered() -> None:
    assert service.withNameFirst(["Andy"], "   ", 10) == ["Andy"]


def testRememberedNamesSurviveARestart() -> None:
    service.rememberName("Andy;Andie")
    service.rememberName("Louise*Francois")
    assert service.loadRecentNames() == ["Louise*Francois", "Andy;Andie"]


def testNoMoreThanTheConfiguredNumberAreKept() -> None:
    for number in range(appConfig.recentFileNames + 3):
        service.rememberName(f"name {number}")
    names = service.loadRecentNames()
    assert len(names) == appConfig.recentFileNames
    assert names[0] == f"name {appConfig.recentFileNames + 2}"


def testNothingSavedGivesNoNames() -> None:
    assert service.loadRecentNames() == []


def testACorruptSaveGivesNoNames() -> None:
    settingsService.writeValue(service.settingsKey, "{not json")
    assert service.loadRecentNames() == []
    settingsService.writeValue(service.settingsKey, '{"a": 1}')
    assert service.loadRecentNames() == []
