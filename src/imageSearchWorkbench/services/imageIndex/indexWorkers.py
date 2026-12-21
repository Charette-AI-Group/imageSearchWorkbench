"""The image index's slow work, each on a thread of its own.

CoverageWorker counts how many images in the search folders are described.
DownloadWorker fetches the model's files: its image half, its text half, or
both, one after the other, its progress counting all of them. IndexWorker
describes every image not yet described, saving as it goes; stopped, it keeps
what it did, and the next run starts where it stopped - an image is skipped
once described, until its file changes. A picture that cannot be read is
noted and passed over; a model that cannot run ends the run, since it would
fail on every image alike.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import (
    FileStamp,
    ImageModel,
    IndexPhase,
    IndexProgress,
    ModelFile,
)
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.imageIndex.embeddingModel import ImageEmbedder
from imageSearchWorkbench.services.imageIndex.imageFiles import listImageFiles
from imageSearchWorkbench.services.imageIndex.imagePixels import (
    UnreadablePicture,
    modelInput,
    readPicture,
)
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore
from imageSearchWorkbench.services.imageIndex.indexText import (
    describeModelError,
    describeStoreError,
)
from imageSearchWorkbench.services.imageIndex.modelFiles import (
    ModelDownloadError,
    downloadFile,
    filePath,
)
from imageSearchWorkbench.services.imageIndex.tiles import tileBoxes
from imageSearchWorkbench.services.searchWorkers import StoppableWorker

logger = logging.getLogger(__name__)


class ModelFailure(Exception):
    """The model failed on a picture it was given; it would fail on the rest alike."""

    def __init__(self, error: Exception) -> None:
        super().__init__(str(error))
        self.error = error


class CoverageWorker(StoppableWorker):
    counted = Signal(object)  # an IndexCoverage
    failed = Signal(str)  # the index could not be read

    def __init__(self, folder: FolderCriteria, databasePath: Path,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.folder = folder
        self.databasePath = databasePath

    def run(self) -> None:
        stamps = listImageFiles(self.folder, self.shouldStop)
        if stamps is None:
            return
        try:
            store = IndexStore(self.databasePath)
            try:
                coverage = store.coverage(stamps)
            finally:
                store.close()
        except (sqlite3.Error, OSError) as error:
            logger.warning("Could not count the described images: %s", error)
            self.failed.emit(describeStoreError(error, self.databasePath))
            return
        if not self.shouldStop():
            self.counted.emit(coverage)


class DownloadWorker(StoppableWorker):
    progressed = Signal(object)  # an IndexProgress, in bytes
    failed = Signal(str)

    def __init__(self, model: ImageModel, files: list[ModelFile],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.model = model
        self.files = list(files)
        self.completed = False
        self.lastReport = 0.0

    def run(self) -> None:
        total = sum(file.size for file in self.files)
        before = 0  # the bytes of the files already fetched
        try:
            for file in self.files:
                def report(done: int, _size: int, before: int = before) -> None:
                    self.report(before + done, total)
                if not downloadFile(file, filePath(self.model, file), report, self.shouldStop):
                    return
                before += file.size
            self.completed = True
        except ModelDownloadError as error:
            self.failed.emit(str(error))

    def report(self, done: int, total: int) -> None:
        now = time.monotonic()
        if now - self.lastReport >= appConfig.indexProgressSeconds or done == total:
            self.lastReport = now
            self.progressed.emit(IndexProgress(IndexPhase.downloading, total, done))


class IndexWorker(StoppableWorker):
    progressed = Signal(object)  # an IndexProgress; the last says finished or stopped
    failed = Signal(str)  # the model could not run, or the index be kept; the run ended

    def __init__(self, folder: FolderCriteria, model: ImageModel, databasePath: Path,
                 makeEmbedder: Callable[[], ImageEmbedder],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.folder = folder
        self.model = model
        self.databasePath = databasePath
        self.makeEmbedder = makeEmbedder
        self.boxes = tileBoxes(appConfig.indexTileGrid)
        self.started = time.monotonic()

    def run(self) -> None:
        self.started = time.monotonic()
        self.progressed.emit(IndexProgress(IndexPhase.listing))
        stamps = listImageFiles(self.folder, self.shouldStop)
        if stamps is None:
            self.progressed.emit(IndexProgress(IndexPhase.stopped, seconds=self.elapsed()))
            return
        try:
            store = IndexStore(self.databasePath)
            try:
                self.describeAll(store, stamps)
            finally:
                store.close()
        except (sqlite3.Error, OSError) as error:
            logger.warning("Could not keep the image descriptions: %s", error)
            self.failed.emit(describeStoreError(error, self.databasePath))

    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def describeAll(self, store: IndexStore, stamps: list[FileStamp]) -> None:
        toDo, described, unreadable = store.sortOut(stamps)
        total = len(stamps)
        if not toDo:
            self.progressed.emit(IndexProgress(IndexPhase.finished, total, total,
                                               unreadable=unreadable, seconds=self.elapsed()))
            return
        self.progressed.emit(IndexProgress(IndexPhase.loading, total, described + unreadable,
                                           unreadable=unreadable))
        try:
            embedder = self.makeEmbedder()
        except Exception as error:  # onnxruntime raises its own kinds for a bad file
            logger.warning("Could not start the model: %s", error)
            self.failed.emit(describeModelError(error, self.model))
            return
        start, lastReport, describedNow, passed = time.monotonic(), 0.0, 0, 0
        for stamp in toDo:
            if self.shouldStop():
                break
            try:
                if self.describeOne(store, embedder, stamp):
                    describedNow += 1
                else:
                    unreadable += 1
            except ModelFailure as failure:
                store.save()
                self.failed.emit(describeModelError(failure.error, self.model))
                return
            passed += 1
            if passed % appConfig.indexSaveEveryImages == 0:
                store.save()
            if time.monotonic() - lastReport >= appConfig.indexProgressSeconds:
                lastReport = time.monotonic()
                self.progressed.emit(self.describing(
                    total, described + describedNow + unreadable, describedNow, unreadable,
                    passed, len(toDo) - passed, lastReport - start))
        store.save()
        phase = IndexPhase.stopped if passed < len(toDo) else IndexPhase.finished
        self.progressed.emit(IndexProgress(phase, total, described + describedNow + unreadable,
                                           describedNow, unreadable, seconds=self.elapsed()))

    def describeOne(self, store: IndexStore, embedder: ImageEmbedder, stamp: FileStamp) -> bool:
        """Describe one image and keep it; False if it could not be read as a picture."""
        try:
            picture = readPicture(str(stamp.path), appConfig.indexReadEdge)
        except UnreadablePicture as error:
            store.putUnreadable(stamp, str(error))
            return False
        try:
            vectors = embedder.embed(modelInput(picture, self.boxes, self.model))
        except Exception as error:
            logger.warning("The model failed on %s: %s", stamp.path, error)
            raise ModelFailure(error) from error
        store.put(stamp, np.asarray(self.boxes, dtype=np.float32), vectors)
        return True

    def describing(self, total: int, done: int, describedNow: int, unreadable: int,
                   passed: int, left: int, seconds: float) -> IndexProgress:
        perSecond = passed / seconds if seconds > 0 and passed >= 2 else None
        secondsLeft = left / perSecond if perSecond else None
        return IndexProgress(IndexPhase.describing, total, done, describedNow, unreadable,
                             perSecond, secondsLeft, self.elapsed())
