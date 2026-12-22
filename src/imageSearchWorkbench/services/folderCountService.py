"""Counting the image files in each search folder, by file type.

A folder with its subfolders can hold tens of thousands of files, so counts
are made off the interface thread. FolderCounter keeps one FolderCountWorker
running for the latest request, and keeps the counts made for the current
criteria (File Types and Include Subfolders); when those change, the old
counts are dropped, since they answer a different question.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from imageSearchWorkbench.models.folderImageCount import CountCriteria, FolderImageCount
from imageSearchWorkbench.services.folderCheckService import folderExists
from imageSearchWorkbench.services.imageSearchService import candidateFiles, imagesStillIn
from imageSearchWorkbench.services.searchWorkers import StoppableWorker

logger = logging.getLogger(__name__)


def countImages(
    folder: Path, criteria: CountCriteria, shouldStop: Callable[[], bool] = lambda: False
) -> FolderImageCount:
    """Count the files of each wanted type in `folder` (and below, if asked)."""
    count = FolderImageCount(folder, criteria)
    if not folderExists(folder):
        count.found = False
        return count
    wanted = set(criteria.extensions)
    unreadable: list[Path] = []
    for path in candidateFiles(folder, criteria.includeSubfolders, unreadable):
        if shouldStop():
            count.complete = False
            break
        extension = path.suffix.lower().lstrip(".")
        if extension in wanted:
            count.byType[extension] = count.byType.get(extension, 0) + 1
    count.unreadableFolders = len(unreadable)
    return count


def typesByCount(count: FolderImageCount) -> list[tuple[str, int]]:
    """The file types found, most numerous first."""
    return sorted(count.byType.items(), key=lambda pair: (-pair[1], pair[0]))


def describeCount(count: FolderImageCount) -> str:
    """The short form for the folder list: '100 jpg, 5 tif, 3 bmp'."""
    if not count.found:
        return "Not found"
    if not count.total:
        return "None"
    return ", ".join(f"{number:,} {extension}" for extension, number in typesByCount(count))


def explainCount(count: FolderImageCount) -> str:
    """The long form, for hovering over a count."""
    if not count.found:
        return "This folder was not found."
    where = ("in this folder and its subfolders" if count.criteria.includeSubfolders
             else "in this folder (subfolders not included)")
    if count.total:
        noun = "image file" if count.total == 1 else "image files"
        text = f"{count.total:,} {noun} {where}: {describeCount(count)}."
    else:
        types = ", ".join(count.criteria.extensions) or "no file types"
        text = f"No image files {where} (looking for {types})."
    if count.unreadableFolders:
        folders = "folder" if count.unreadableFolders == 1 else "folders"
        text += (f"\n{count.unreadableFolders} {folders} could not be read, "
                 "so there may be more.")
    return text


class FolderCountWorker(StoppableWorker):
    """Counts each folder in turn, reporting each as soon as it is done."""

    # A FolderImageCount; one that was stopped part-way says so (complete is False).
    counted = Signal(object)

    def __init__(self, folders: list[Path], criteria: CountCriteria,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.folders = list(folders)
        self.criteria = criteria

    def run(self) -> None:
        for folder in self.folders:
            if self.shouldStop():
                return
            self.counted.emit(countImages(folder, self.criteria, self.shouldStop))


class FolderCounter(QObject):
    """Keeps the folder counts for the current criteria, counting what is missing."""

    # A complete FolderImageCount for the criteria last asked for.
    counted = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.criteria: CountCriteria | None = None
        self.results: dict[str, FolderImageCount] = {}
        self.worker: FolderCountWorker | None = None
        self.retired: list[FolderCountWorker] = []

    def resultFor(self, folder: Path) -> FolderImageCount | None:
        return self.results.get(str(folder))

    def want(self, folders: list[Path], criteria: CountCriteria) -> list[Path]:
        """Make sure each folder is counted for `criteria`; returns those still to come."""
        if criteria != self.criteria:
            self.criteria = criteria
            self.results.clear()
        needed = [folder for folder in folders if str(folder) not in self.results]
        worker = self.worker
        if (worker is not None and worker.criteria == criteria
                and {str(folder) for folder in needed} <= {str(f) for f in worker.folders}):
            return needed  # already on its way
        self.retire()
        if needed:
            self.worker = FolderCountWorker(needed, criteria, parent=self)
            # A bound method, so Qt queues each count onto the interface thread.
            self.worker.counted.connect(self.onCounted)
            self.worker.finished.connect(self.onWorkerFinished)
            self.worker.start()
        return needed

    def onCounted(self, count: FolderImageCount) -> None:
        if count.complete and count.criteria == self.criteria:
            self.results[str(count.folder)] = count
            self.counted.emit(count)

    def imageDeleted(self, image: Path) -> None:
        """One image fewer in each folder counted that holds it, without counting again."""
        extension = image.suffix.lower().lstrip(".")
        for count in self.results.values():
            if count.byType.get(extension) and imagesStillIn(
                    [image], [count.folder], count.criteria.includeSubfolders):
                count.byType[extension] -= 1
                if not count.byType[extension]:
                    del count.byType[extension]
                self.counted.emit(count)

    def retire(self) -> None:
        if self.worker is not None:
            self.worker.requestStop()
            self.retired.append(self.worker)
            self.worker = None

    def onWorkerFinished(self) -> None:
        worker = self.sender()
        if worker is self.worker:
            self.worker = None
        elif worker in self.retired:
            self.retired.remove(worker)
        if isinstance(worker, FolderCountWorker):
            worker.deleteLater()

    def isCounting(self) -> bool:
        return self.worker is not None or bool(self.retired)

    def shutDown(self, waitMilliseconds: int) -> None:
        """Stop counting and wait for the threads to end."""
        self.retire()
        for worker in list(self.retired):
            worker.wait(waitMilliseconds)
