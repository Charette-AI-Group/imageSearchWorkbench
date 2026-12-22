"""Handing an image to Windows: open it in its viewer, or show it in File Explorer.

Each returns what it did, for the status bar, or raises OpenFailure with the
whole reason, for a dialog.

File Explorer is asked through the shell, as its own Open File Location does:
SHOpenFolderAndSelectItems opens the image's folder - in the window already
showing it, if there is one - with the image selected. explorer.exe
/select,"<path>" was tried first, and opened the folder with nothing selected.
The shell needs COM, which is set up for the call on the thread that makes it;
showInFileExplorer waits on the folder and on File Explorer, so it belongs on a
thread of its own (a network drive can take a while).
"""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


class OpenFailure(Exception):
    """Why an image could not be handed over; the message is whole, for a dialog."""


def goneText(path: Path) -> str:
    return (f"The image is no longer there:\n\n{path}\n\nIt may have been moved or deleted "
            "since the search. Run the search again to refresh the results.")


def openInViewer(path: Path) -> str:
    """Open the image in whatever the system opens that kind of file with."""
    if not path.is_file():
        raise OpenFailure(goneText(path))
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        raise OpenFailure(f"No program opened the image:\n\n{path}\n\nCheck that a default app "
                          f"is set for {path.suffix or 'this kind of'} files in Windows Settings "
                          "> Apps > Default apps.")
    return f"Opened {path.name} in your default viewer."


def showInFileExplorer(path: Path) -> str:
    """Open File Explorer at the image's folder, with the image selected."""
    if not path.is_file():
        raise OpenFailure(goneText(path))
    try:
        selectInExplorer(str(path))
    except OSError as error:
        raise OpenFailure(f"File Explorer could not be opened at the image:\n\n{path}\n\n"
                          f"{error}") from error
    return f"Opened the location of {path.name} in File Explorer."


coinitApartmentThreaded = 0x2
comReady = (0, 1)  # S_OK, S_FALSE (already set up on this thread): either is undone after


def selectInExplorer(path: str) -> None:
    """SHOpenFolderAndSelectItems for the file at `path`; OSError if Windows will not."""
    if sys.platform != "win32":
        raise OSError("File Explorer is part of Windows, which this is not.")
    shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
    shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                                   ctypes.c_void_p, ctypes.c_ulong]
    shell32.SHOpenFolderAndSelectItems.restype = ctypes.HRESULT  # a failure raises OSError
    started = ole32.CoInitializeEx(None, coinitApartmentThreaded) in comReady
    try:
        item = shell32.ILCreateFromPathW(path)  # the shell's own name for the file
        if not item:
            raise OSError("Windows could not find the image to select.")
        try:
            shell32.SHOpenFolderAndSelectItems(item, 0, None, 0)
        finally:
            shell32.ILFree(item)
    finally:
        if started:
            ole32.CoUninitialize()
