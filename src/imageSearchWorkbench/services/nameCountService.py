"""Counting the images in the search folders that File Name Contains would keep.

The count follows the typing, so it is made off the interface thread: listing
every image file in the search folders can take a while on a big drive.
NameCounter lists them once and keeps the list while the folders, Include
Subfolders and File Types stay the same - for `nameListLifetimeSeconds`, so a
file added or renamed since is seen soon enough. Each new text is then only
matched against the names kept, which takes no time to speak of.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.fileNamePatternService import (
    alternativesOf,
    fileNameMatches,
)
from imageSearchWorkbench.services.imageSearchService import candidateFiles
from imageSearchWorkbench.services.searchWorkers import StoppableWorker

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ListingKey:
    """What decides which names there are to count."""

    folders: tuple[str, ...]
    includeSubfolders: bool
    extensions: tuple[str, ...]


def keyOf(folder: FolderCriteria) -> ListingKey:
    return ListingKey(tuple(str(path) for path in folder.folders),
                      folder.includeSubfolders, tuple(folder.extensions))


@dataclass(frozen=True)
class NameCount:
    text: str  # as typed
    matched: int
    total: int  # image files in the search folders, each once


def listImageNames(
    folder: FolderCriteria, shouldStop: Callable[[], bool] = lambda: False
) -> list[str] | None:
    """The name of each image file a search would look at, each file once; None if stopped."""
    wanted = set(folder.extensions)
    seen: set[str] = set()
    names: list[str] = []
    unreadable: list[Path] = []
    for root in folder.folders:
        for path in candidateFiles(root, folder.includeSubfolders, unreadable):
            if shouldStop():
                return None
            if path.suffix.lstrip(".").lower() not in wanted:
                continue
            key = os.path.normcase(str(path))
            if key not in seen:  # overlapping folders hold some files twice
                seen.add(key)
                names.append(path.name)
    return names


def countMatches(names: list[str], text: str) -> int:
    if not alternativesOf(text):
        return len(names)
    return sum(1 for name in names if fileNameMatches(name, text))


def imagesText(count: int) -> str:
    return f"{count:,} image" if count == 1 else f"{count:,} images"


def describeNameCount(count: NameCount) -> str:
    """What the count under File Name Contains says: 'Matches 2 of 1,307 images'.

    Left empty, it says so, and that every image is kept: an empty box is a search too.
    """
    if count.total == 0:
        return "No images in the search folders"
    if not alternativesOf(count.text):
        return "Left empty: all " + imagesText(count.total)
    if count.matched == count.total:
        return "Matches all " + imagesText(count.total)
    if count.matched == 0:
        return "Matches none of " + imagesText(count.total)
    return f"Matches {count.matched:,} of " + imagesText(count.total)


@dataclass(frozen=True)
class CountResult:
    key: ListingKey
    names: list[str]
    listedAt: float | None  # time.monotonic() if the names were listed for this count
    count: NameCount


class NameCountWorker(StoppableWorker):
    """Lists the names, unless given them, and counts those `text` keeps."""

    counted = Signal(object)  # a CountResult

    def __init__(self, folder: FolderCriteria, text: str, names: list[str] | None,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.folder = folder
        self.key = keyOf(folder)
        self.text = text
        self.names = names
        self.listing = names is None  # until its names have reached the counter

    def run(self) -> None:
        names, listedAt = self.names, None
        if names is None:
            names = listImageNames(self.folder, self.shouldStop)
            if names is None:
                return
            listedAt = time.monotonic()
        if self.shouldStop():
            return
        count = NameCount(self.text, countMatches(names, self.text), len(names))
        self.counted.emit(CountResult(self.key, names, listedAt, count))


class NameCounter(QObject):
    """Keeps the count for the folders and text last asked for, and the names behind it."""

    counted = Signal(object)  # a NameCount for the folders and text last asked for

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.folder: FolderCriteria | None = None
        self.key: ListingKey | None = None
        self.text: str | None = None
        self.lastCount: NameCount | None = None
        self.names: list[str] | None = None
        self.namesKey: ListingKey | None = None
        self.listedAt = 0.0
        self.worker: NameCountWorker | None = None
        self.retired: list[NameCountWorker] = []

    def totalFor(self, folder: FolderCriteria) -> int | None:
        """How many image files these folders hold, if counted; None until then."""
        if self.namesKey == keyOf(folder) and self.names is not None:
            return len(self.names)
        return None

    def want(self, folder: FolderCriteria, text: str) -> None:
        """Count the names `text` keeps in these folders, unless that is done or under way."""
        key = keyOf(folder)
        if (key, text) == (self.key, self.text) and (
                self.worker is not None or self.lastCount is not None):
            return
        self.folder, self.key, self.text, self.lastCount = folder, key, text, None
        worker = self.worker
        if worker is not None and worker.key == key and worker.listing:
            return  # once listed, its names are counted again for this text
        self.start()

    def start(self) -> None:
        self.retire()
        fresh = (self.namesKey == self.key
                 and time.monotonic() - self.listedAt < appConfig.nameListLifetimeSeconds)
        self.worker = NameCountWorker(self.folder, self.text or "",
                                      self.names if fresh else None, parent=self)
        # A bound method, so Qt queues the count onto the interface thread.
        self.worker.counted.connect(self.onCounted)
        self.worker.finished.connect(self.onWorkerFinished)
        self.worker.start()

    def imageDeleted(self, image: Path) -> None:
        """An image in the search folders was deleted: count again, without its name."""
        if self.names is None or image.name not in self.names:
            return
        self.names = list(self.names)  # a worker may be going through the old list
        self.names.remove(image.name)
        if self.lastCount is not None and self.key == self.namesKey:
            self.lastCount = None
            self.start()

    def onCounted(self, result: CountResult) -> None:
        if result.key != self.key:
            return  # the folders changed while it counted
        if result.listedAt is not None:
            self.names, self.namesKey, self.listedAt = result.names, result.key, result.listedAt
            # Its thread may take a moment more to end. A text wanted meanwhile
            # must not wait for names from it: they are here, and no more come.
            self.sender().listing = False
        if result.count.text == self.text:
            self.lastCount = result.count
            self.counted.emit(result.count)
        elif self.sender() is self.worker:
            self.start()  # the text changed while the names were being listed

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
        if isinstance(worker, NameCountWorker):
            worker.deleteLater()

    def isCounting(self) -> bool:
        return self.worker is not None or bool(self.retired)

    def shutDown(self, waitMilliseconds: int) -> None:
        """Stop counting and wait for the threads to end."""
        self.retire()
        for worker in list(self.retired):
            worker.wait(waitMilliseconds)
