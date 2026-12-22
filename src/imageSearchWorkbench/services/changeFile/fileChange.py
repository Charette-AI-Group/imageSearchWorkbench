"""What every change to an image's file has in common: renaming, rotating, deleting.

They take turns (`changing`), so two asked for quickly - Rotate Right twice -
never work on one file at once. A file in use for a moment is tried again
(`whenFree`). New contents are written whole to a file beside it, which then takes
its place (`replaceContents`), so an image is never left half written. And a
failure is explained in full for a dialog (`describeFailure`): what was tried,
why it failed, what to do.

All of it is slow I/O: call it off the interface thread.
"""

from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

changing = threading.Lock()  # held while a file is being changed

# A file held open for a moment (a thumbnail being read, a sync client, a virus
# scan) refuses to be changed; it is tried again this often before giving up.
attempts = 6
pauseSeconds = 0.1


class ChangeRefused(Exception):
    """A change that cannot be made: why, and what to do about it, each in whole sentences."""

    def __init__(self, reason: str, advice: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.advice = advice


def whenFree[Result](action: Callable[[], Result]) -> Result:
    """`action()`, tried again for a moment while Windows says the file is in use."""
    for _attempt in range(attempts - 1):
        try:
            return action()
        except PermissionError:
            time.sleep(pauseSeconds)
    return action()


def describeFailure(what: str, path: Path, error: Exception, otherwise: str) -> str:
    """The whole story for the failure dialog. `what` could not be done; `otherwise` is
    another way to do it, for an error with no better advice."""
    if isinstance(error, ChangeRefused):
        reason, advice = error.reason, error.advice
    elif isinstance(error, FileNotFoundError):
        reason = "The file is no longer there."
        advice = ("It may have been moved, renamed or deleted since the search. "
                  "Run the search again to refresh the results.")
    elif isinstance(error, PermissionError):
        reason = "Windows did not allow it."
        advice = ("If the image is open in another program, close it and try again. "
                  "Otherwise check that you may change files in this folder.")
    else:
        reason = getattr(error, "strerror", None) or str(error)
        advice = f"Try again, or {otherwise}."
    return f"{what}\n\n{reason}\n\n{advice}\n\nFolder: {path.parent}"


def replaceContents(path: Path, contents: bytes) -> None:
    """Give the file at `path` new contents, all or none of them."""
    handle, name = tempfile.mkstemp(prefix=".changing-", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(contents)
            file.flush()
            os.fsync(file.fileno())  # on the drive before it replaces anything
        whenFree(lambda: takePlaceOf(temporary, path))
    finally:
        temporary.unlink(missing_ok=True)  # there only if it did not take the place


# What ReplaceFileW says when it could not finish.
fileMissing = (2, 3)
inUse = (5, 32, 33, 1175)  # nothing has changed: it can be tried again
ignoreMergeErrors = 0x2


def takePlaceOf(temporary: Path, path: Path) -> None:
    """Put `temporary` in place of the file at `path`, which must be there.

    Windows' own ReplaceFileW keeps what belongs to the file rather than to its
    contents: when it was created, who may open it, and its attributes.
    """
    if not path.exists():
        raise FileNotFoundError(2, "No such file", str(path))
    if sys.platform != "win32":
        os.replace(temporary, path)
        return
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.ReplaceFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                      ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    if kernel32.ReplaceFileW(str(path), str(temporary), None, ignoreMergeErrors, None, None):
        return
    code = ctypes.get_last_error()
    if code in fileMissing:
        raise FileNotFoundError(2, "No such file", str(path))
    if code in inUse:
        raise PermissionError(13, "The file is in use", str(path))
    # A drive that does not know how, or a replacement half done: a plain move does it.
    os.replace(temporary, path)
