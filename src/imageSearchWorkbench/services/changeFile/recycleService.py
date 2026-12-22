"""Moving an image to the Windows Recycle Bin, from where it can be restored.

Qt asks Windows to recycle the file, and to refuse rather than delete it for good
where it cannot be: a network drive or a USB stick has no Recycle Bin. The file
is then left as it is, and the reason says so.
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QFile

from imageSearchWorkbench.services.changeFile.fileChange import (
    ChangeRefused,
    changing,
    describeFailure,
    whenFree,
)

fixedDrive = 3  # GetDriveTypeW: a drive that stays in the computer, or acts like one


def recycleFile(path: Path) -> None:
    """Move the file to the Recycle Bin; never deletes it for good. Slow I/O: off-thread.

    Raises FileNotFoundError if it has gone, ChangeRefused where there is no
    Recycle Bin, and PermissionError if Windows would not move it.
    """
    with changing:
        whenFree(lambda: recycleOnce(path))


def recycleOnce(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(2, "No such file", str(path))
    if sendToBin(path):
        return
    if not hasRecycleBin(path):
        raise ChangeRefused("The drive it is on has no Recycle Bin, so it was left where it "
                            "is.", "To delete it for good, delete it in File Explorer.")
    raise PermissionError(13, "Windows did not move it to the Recycle Bin", str(path))


def sendToBin(path: Path) -> bool:
    return QFile(str(path)).moveToTrash()


def hasRecycleBin(path: Path) -> bool:
    if sys.platform != "win32":
        return True
    return ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.anchor)) == fixedDrive


def describeRecycleError(error: Exception, path: Path) -> str:
    return describeFailure(f"{path.name} could not be moved to the Recycle Bin.", path, error,
                           "delete the image in File Explorer")
