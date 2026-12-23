"""Where each button's file dialog opens: where that button was last used.

Each button keeps a folder of its own, saved with the settings. Left to itself,
Windows keeps one for all the dialogs of a program, and for every program run by
the same python.exe, so Add Folders... opened where Choose Image... had been, or
where another project had.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QStandardPaths

from imageSearchWorkbench.services import settingsService
from imageSearchWorkbench.services.folderCheckService import nearestExistingFolder

searchFoldersKey = "browse/searchFolders"  # Add Folders...
pictureKey = "browse/pictureToLookFor"  # Choose Image...


def remember(key: str, folder: Path) -> None:
    settingsService.writeValue(key, str(folder))


def remembered(key: str) -> Path | None:
    stored = settingsService.openSettings().value(key, "")
    return Path(stored) if isinstance(stored, str) and stored else None


def picturesFolder() -> Path:
    location = QStandardPaths.StandardLocation.PicturesLocation
    return Path(QStandardPaths.writableLocation(location) or Path.home())


def startFor(key: str, otherwise: Path | None = None) -> Path:
    """The folder to open at: where `key`'s button was last used, else `otherwise`, else
    the user's Pictures folder.

    One that is gone gives its closest existing parent, and one on a drive that is not
    there gives the next. Always a folder, as with none Windows would choose.
    """
    for folder in (remembered(key), otherwise, picturesFolder()):
        existing = nearestExistingFolder(folder) if folder is not None else None
        if existing is not None:
            return existing
    return Path.home()
