"""Tests for the startup splash screen."""

from __future__ import annotations

import time

import pytest
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QWidget

import imageSearchWorkbench.main as entry
from imageSearchWorkbench import appConfig
from imageSearchWorkbench.ui import splashScreen


@pytest.fixture(autouse=True)
def splashOn(monkeypatch) -> None:
    """Whatever the machine running the tests has set."""
    monkeypatch.delenv(appConfig.noSplashEnvVar, raising=False)


def testTheSplashCarriesTheAppsNameAndIcon(qapp) -> None:
    splash = splashScreen.makeSplash()

    try:
        assert splash is not None
        assert splash.isVisible()
        assert (splash.width(), splash.height()) == (splashScreen.splashWidth,
                                                     splashScreen.splashHeight)
        assert not splash.pixmap.isNull()
        assert appConfig.iconFile.is_file()
    finally:
        splash.close()


def testItCanBeSwitchedOff(qapp, monkeypatch) -> None:
    monkeypatch.setenv(appConfig.noSplashEnvVar, "1")

    assert splashScreen.splashDisabled()
    assert splashScreen.makeSplash() is None


def testWithoutASplashTheHelpersDoNothing(qapp) -> None:
    """main() calls these whether or not there is a splash to call them on."""
    splashScreen.report(None, "Loading...")
    splashScreen.finish(None, None)


def testTheProgressMessageIsShown(qapp) -> None:
    splash = splashScreen.makeSplash()

    try:
        splashScreen.report(splash, "Building the window...")
        assert splash.message == "Building the window..."
    finally:
        splash.close()


def testTheSplashIsTakenDownAsTheWindowAppears(qapp, qtbot) -> None:
    splash = splashScreen.makeSplash()
    window = QWidget()
    qtbot.addWidget(window)
    window.show()

    splashScreen.finish(splash, window)

    assert not splash.isVisible()
    assert window.isVisible()


def testTheWindowIsImportedOnlyAfterTheSplashIsUp() -> None:
    """The point of the splash: the wait it covers must come after it."""
    assert not hasattr(entry, "MainWindow")
    constants = entry.main.__code__.co_consts
    assert any("Loading the search tools" in c for c in constants if isinstance(c, str))


def testTheSplashIsCheapToPutUp(qapp) -> None:
    """A splash that costs a big part of the wait it covers is worse than none."""
    started = time.perf_counter()
    splash = splashScreen.makeSplash()
    elapsed = time.perf_counter() - started

    try:
        assert splash is not None
        assert elapsed < 0.5, f"the splash took {elapsed:.2f} s to appear"
    finally:
        splash.close()


def testTheTextFitsBesideTheIcon(qapp) -> None:
    """Text wider than its space would be clipped.

    Measured in the font Windows draws it in, which the offscreen plugin does
    not have, so this skips there and runs under a plain `pytest`."""
    if qapp.platformName() == "offscreen":
        pytest.skip("the offscreen platform does not measure text as Windows does")
    room = splashScreen.splashWidth - splashScreen.textLeft - 20

    assert QFontMetrics(splashScreen.titleFont()).horizontalAdvance(appConfig.appName) <= room
    assert QFontMetrics(splashScreen.subtitleFont()).horizontalAdvance(
        appConfig.appTagline) <= room


def testTheIconAndTheTextShareTheirMiddleAboveTheProgressLine(qapp) -> None:
    baselines, middle = splashScreen.textBaselines()
    assert baselines == sorted(baselines)
    assert abs(middle - (splashScreen.splashHeight - splashScreen.messageRoom) / 2) < 1
    assert baselines[-1] < splashScreen.splashHeight - splashScreen.messageRoom
