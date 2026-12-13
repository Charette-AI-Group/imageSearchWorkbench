"""Renaming an image file: the rules a new name must meet, and the rename itself.

Only the name part is renamed; the extension stays as it is, so a JPEG never
stops being opened as one. A name must be one Windows accepts, and must not
be taken by another file in the same folder - a rename never replaces a file.
Changing only the case of a name ("img" to "IMG") is the same file, and allowed.

`checkName` is cheap and does no I/O: it is called on every keystroke, with
the folder's names read once beforehand by `namesInFolder`, off the interface
thread. `renameFile` checks again right before renaming, since the folder may
have changed meanwhile.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

forbiddenCharacters = '\\/:*?"<>|'
reservedNames = frozenset({"CON", "PRN", "AUX", "NUL",
                           *(f"COM{number}" for number in range(1, 10)),
                           *(f"LPT{number}" for number in range(1, 10))})
maxNameLength = 255
# A file held open for a moment (a thumbnail being read, a sync client, a virus
# scan) refuses to be renamed; it is tried again this often before giving up.
renameAttempts = 6
renamePauseSeconds = 0.1


def splitName(path: Path) -> tuple[str, str]:
    """('IMG_2041', '.jpg'): the part that may be edited, and the extension that may not."""
    return path.stem, path.suffix


def checkName(stem: str, suffix: str, currentName: str,
              namesInFolder: frozenset[str] | None) -> str:
    """What is wrong with `stem + suffix` as the file's new name; empty if nothing is.

    `namesInFolder` are the folder's names, casefolded; None while they are
    not known yet, in which case only the name itself is checked.
    """
    name = stem + suffix
    if not stem.strip():
        return "Type a name."
    bad = [character for character in forbiddenCharacters if character in stem]
    if bad or any(ord(character) < 32 for character in stem):
        shown = " ".join(bad) if bad else "control characters"
        return f"A file name cannot contain {shown}"
    if stem.split(".")[0].strip().upper() in reservedNames:
        return f"{stem} is a name Windows keeps for itself."
    if name.endswith((" ", ".")):
        return "A file name cannot end with a space or a dot."
    if len(name) > maxNameLength:
        return f"That name is {len(name) - maxNameLength} characters too long."
    if (namesInFolder is not None and name.casefold() != currentName.casefold()
            and name.casefold() in namesInFolder):
        return f"{name} already exists in this folder."
    return ""


def namesInFolder(folder: Path) -> frozenset[str]:
    """Every name in `folder`, casefolded, as Windows compares them. Slow I/O: off-thread."""
    return frozenset(name.casefold() for name in os.listdir(folder))


def renameFile(path: Path, newStem: str) -> Path:
    """Rename `path` to `newStem` plus its own extension; returns the new path.

    Raises ValueError for a name `checkName` rejects, FileExistsError if
    another file has the name, and OSError for anything the system refuses
    (the file is open elsewhere, or has gone). Slow I/O: call it off-thread.
    """
    stem, suffix = splitName(path)
    if newStem == stem:
        return path
    target = path.with_name(newStem + suffix)
    problem = checkName(newStem, suffix, path.name, None)
    if problem:
        raise ValueError(problem)
    sameFile = os.path.normcase(str(target)) == os.path.normcase(str(path))
    if not sameFile and target.exists():
        raise FileExistsError(f"{target.name} already exists in this folder.")
    for attempt in range(1, renameAttempts + 1):
        try:
            path.rename(target)
            return target
        except PermissionError:
            if attempt == renameAttempts:
                raise
            time.sleep(renamePauseSeconds)  # on the rename's own thread, never the window's
    return target


def describeRenameError(error: Exception, path: Path, newStem: str) -> str:
    """The whole story for the failure dialog: what was tried, why it failed, what to do."""
    newName = newStem + path.suffix
    if isinstance(error, (ValueError, FileExistsError)):
        reason = str(error)
        advice = "Choose another name."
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
        advice = "Try again, or rename the file in File Explorer."
    return (f"{path.name} could not be renamed to {newName}.\n\n{reason}\n\n{advice}\n\n"
            f"Folder: {path.parent}")
