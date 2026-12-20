"""Finding the image files in the search folders, each with what says it changed."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.imageSearchService import candidateEntries


def fileKey(path: Path) -> str:
    """A path as Windows compares it, so one file is one entry in the index."""
    return os.path.normcase(os.path.normpath(str(path)))


def listImageFiles(
    folder: FolderCriteria, shouldStop: Callable[[], bool] = lambda: False
) -> list[FileStamp] | None:
    """Every image file a search of these folders looks at, each once; None if stopped."""
    wanted = set(folder.extensions)
    seen: set[str] = set()
    stamps: list[FileStamp] = []
    unreadable: list[Path] = []
    for root in folder.folders:
        for entry in candidateEntries(root, folder.includeSubfolders, unreadable):
            if shouldStop():
                return None
            path = Path(entry.path)
            if path.suffix.lstrip(".").lower() not in wanted:
                continue
            key = fileKey(path)
            if key in seen:  # overlapping folders hold some files twice
                continue
            seen.add(key)
            try:
                status = entry.stat()
            except OSError:
                continue
            stamps.append(FileStamp(path, status.st_mtime, status.st_size))
    return stamps
