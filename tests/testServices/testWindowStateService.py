"""Tests for what the window remembers between sessions."""

from __future__ import annotations

from PySide6.QtCore import QByteArray

from imageSearchWorkbench.services import settingsService, windowStateService


def testNothingIsRememberedOnTheFirstRun() -> None:
    assert windowStateService.loadGeometry() is None


def testTheGeometryComesBackAsSaved() -> None:
    blob = QByteArray(b"\x01\xd9\xd0\xcb geometry")

    windowStateService.saveGeometry(blob)

    assert windowStateService.loadGeometry() == blob


def testASavedValueThatIsNotGeometryIsIgnored() -> None:
    """A hand-edited settings file must not stop the app opening."""
    settingsService.writeValue(windowStateService.geometryKey, "not a geometry")

    assert windowStateService.loadGeometry() is None
