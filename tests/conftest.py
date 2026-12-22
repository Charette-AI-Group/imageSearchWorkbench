"""Shared pytest configuration."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services.changeFile import recycleService


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture(autouse=True)
def isolatedSettings(tmp_path, monkeypatch):
    """Keep tests out of the real settings, models and image index, old names included."""
    monkeypatch.setattr(appConfig, "settingsFile", tmp_path / "settings.ini")
    monkeypatch.setattr(appConfig, "legacySettingsFiles", [])
    monkeypatch.setattr(appConfig, "modelsDir", tmp_path / "models")
    monkeypatch.setattr(appConfig, "imageIndexDir", tmp_path / "imageIndex")


@pytest.fixture(autouse=True)
def recycled(tmp_path_factory, monkeypatch) -> list[Path]:
    """Keep tests out of the real Recycle Bin: what was sent goes to a folder instead."""
    sent: list[Path] = []

    def sendToBin(path: Path) -> bool:
        path.rename(tmp_path_factory.mktemp("bin") / path.name)
        sent.append(path)
        return True

    monkeypatch.setattr(recycleService, "sendToBin", sendToBin)
    return sent


@pytest.fixture(autouse=True)
def restoreColorScheme(qapp):
    """A forced colour scheme is global; put it back after every test."""
    yield
    qapp.styleHints().unsetColorScheme()


@pytest.fixture
def observableColorScheme(qapp) -> bool:
    """Whether this platform plugin reports a forced colour scheme back.

    The offscreen plugin accepts setColorScheme and then still answers
    Unknown, and createNewApp runs the suite that way - so asserting on what
    Qt ended up painting with would fail a brand new app over something that
    works. Tests that want to observe the result skip when this is False; what
    the service actually does is covered separately, with no platform involved.
    """
    hints = qapp.styleHints()
    hints.setColorScheme(Qt.ColorScheme.Dark)
    supported = hints.colorScheme() == Qt.ColorScheme.Dark
    hints.unsetColorScheme()
    return supported
