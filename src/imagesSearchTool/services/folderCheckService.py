"""Whether the saved search folders still exist.

Asking can be slow - a network share that has gone away, or a drive letter
for an unplugged disk, can stall each check for seconds - so the app asks
from FolderCheckWorker, off the interface thread.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QThread, Signal

logger = logging.getLogger(__name__)


def folderExists(folder: Path) -> bool:
    """False for anything that cannot be confirmed as a folder, errors included."""
    try:
        return folder.is_dir()
    except OSError as error:
        logger.info("Could not check %s: %s", folder, error)
        return False


def missingFolders(folders: list[Path]) -> list[Path]:
    """The folders that are not there, in the order given."""
    return [folder for folder in folders if not folderExists(folder)]


def nearestExistingFolder(folder: Path) -> Path | None:
    """`folder` itself if it exists, else its closest existing parent; None if none does.

    Where a folder dialog should open for a folder that has gone, so the
    reader starts next to where it was rather than somewhere unrelated.
    """
    for candidate in (folder, *folder.parents):
        if folderExists(candidate):
            return candidate
    return None


def describeCheck(checked: int, missing: int) -> str:
    """The status line after the check at startup."""
    if not missing:
        return ("The saved search folder was found." if checked == 1
                else f"All {checked} saved search folders were found.")
    if missing == 1:
        return ("1 saved search folder no longer exists. "
                "It is marked in the Search Folders list.")
    return (f"{missing} saved search folders no longer exist. "
            "They are marked in the Search Folders list.")


class FolderCheckWorker(QThread):
    """Reports which of `folders` are missing."""

    # The missing folders, as a list of Path.
    checked = Signal(list)

    def __init__(self, folders: list[Path], parent: object | None = None) -> None:
        super().__init__(parent)
        self.folders = list(folders)

    def run(self) -> None:
        self.checked.emit(missingFolders(self.folders))
