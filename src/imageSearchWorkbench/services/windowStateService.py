"""Where the window was, restored at the next start (as in activeControlBeamPlate).

The window's size and position are kept in the settings file as Qt's own
geometry blob, written when the window closes. Restoring it checks the saved
position against the screens that exist now, so a window last used on a
monitor that is no longer attached comes back on screen instead of somewhere
invisible. Maximised is part of the blob too.
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray

from imageSearchWorkbench.services import settingsService

geometryKey = "window/geometry"


def loadGeometry() -> QByteArray | None:
    """The saved geometry, or None on the first run."""
    value = settingsService.openSettings().value(geometryKey)
    return value if isinstance(value, QByteArray) and not value.isEmpty() else None


def saveGeometry(state: QByteArray) -> None:
    settingsService.writeValue(geometryKey, state)
