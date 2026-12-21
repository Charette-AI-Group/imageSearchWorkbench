"""The image index, as the interface sees it: count, describe, stop.

`describe(folder)` downloads the model first if it is not here yet - the
interface asks the user before calling it - then describes the images in
those folders. With `withText`, for Describe It, the model's text half is
downloaded too, if missing. One run at a time; it goes on while the user does other
things, and ends cleanly when the app closes. `countCoverage(folder)` says
how many of the images in some folders are described already.

Every answer comes back by signal on the interface thread: results are
connected to bound methods of this object, which Qt queues across threads.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import (
    ImageModel,
    IndexPhase,
    IndexProgress,
    ModelFile,
)
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.embeddingModel import (
    ImageEmbedder,
    OnnxImageEmbedder,
)
from imageSearchWorkbench.services.imageIndex.indexStore import indexPath
from imageSearchWorkbench.services.imageIndex.indexWorkers import (
    CoverageWorker,
    DownloadWorker,
    IndexWorker,
)
from imageSearchWorkbench.services.searchWorkers import StoppableWorker

downloadFailedTitle = "Could Not Download the AI Model"
modelFailedTitle = "Could Not Index the Images"
coverageFailedTitle = "Could Not Count the Indexed Images"


class ImageIndexer(QObject):
    coverageCounted = Signal(object)  # an IndexCoverage for the folders last asked about
    coverageFailed = Signal(str, str)  # title and message, for a dialog
    progressed = Signal(object)  # an IndexProgress while downloading or describing
    # The run's last IndexProgress, finished or stopped; every run ends with one,
    # a failed run too (after `failed`).
    finished = Signal(object)
    failed = Signal(str, str)  # title and message, for a dialog

    def __init__(self, model: ImageModel = modelFiles.defaultImageModel,
                 makeEmbedder: Callable[[], ImageEmbedder] | None = None,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.model = model
        self.makeEmbedder = makeEmbedder or (lambda: OnnxImageEmbedder(
            modelFiles.modelFilePath(model), appConfig.indexThreads))
        self.folder: FolderCriteria | None = None  # being described
        self.runWorker: StoppableWorker | None = None  # downloading or describing
        self.coverageWorker: CoverageWorker | None = None
        self.retired: list[StoppableWorker] = []
        self.lastProgress = IndexProgress(IndexPhase.listing)

    def databasePath(self) -> Path:
        return indexPath(appConfig.imageIndexDir, self.model.id)

    def isInstalled(self) -> bool:
        return modelFiles.isInstalled(self.model)

    def isTextInstalled(self) -> bool:
        return modelFiles.isTextInstalled(self.model)

    def missingFiles(self, withText: bool) -> list[ModelFile]:
        """The files a run would download first; the text half's only `withText`."""
        return modelFiles.missingFiles(self.model, withText)

    def isBusy(self) -> bool:
        return self.runWorker is not None

    # ------------------------------------------------------------ coverage --

    def countCoverage(self, folder: FolderCriteria) -> None:
        self.retire(self.coverageWorker)
        worker = CoverageWorker(dataclasses.replace(folder, folders=list(folder.folders)),
                                self.databasePath(), parent=self)
        worker.counted.connect(self.onCoverageCounted)
        worker.failed.connect(self.onCoverageFailed)
        worker.finished.connect(self.onWorkerFinished)
        self.coverageWorker = worker
        worker.start()

    def onCoverageCounted(self, coverage: object) -> None:
        if self.sender() is self.coverageWorker:
            self.coverageCounted.emit(coverage)

    def onCoverageFailed(self, message: str) -> None:
        if self.sender() is self.coverageWorker:
            self.coverageFailed.emit(coverageFailedTitle, message)

    # ---------------------------------------------------------------- runs --

    def describe(self, folder: FolderCriteria, withText: bool = False) -> None:
        """Describe the images in these folders, downloading the model first if need be.

        `withText`: Describe It is chosen, so its text half is downloaded too if missing.
        """
        if self.isBusy():
            return
        self.folder = dataclasses.replace(folder, folders=list(folder.folders))
        missing = self.missingFiles(withText)
        if missing:
            self.startDownloading(missing)
        else:
            self.startDescribing()

    def startDownloading(self, files: list[ModelFile]) -> None:
        worker = DownloadWorker(self.model, files, parent=self)
        worker.progressed.connect(self.onProgress)
        worker.failed.connect(self.onDownloadFailed)
        worker.finished.connect(self.onDownloadFinished)
        self.runWorker = worker
        worker.start()

    def onDownloadFinished(self) -> None:
        worker = self.endRun()
        if isinstance(worker, DownloadWorker) and worker.completed:
            self.startDescribing()  # the run goes on
        elif worker is not None:
            self.finished.emit(IndexProgress(IndexPhase.stopped))

    def onDownloadFailed(self, message: str) -> None:
        if self.sender() is self.runWorker:
            self.failed.emit(downloadFailedTitle, message)

    def startDescribing(self) -> None:
        worker = IndexWorker(self.folder, self.model, self.databasePath(), self.makeEmbedder,
                             parent=self)
        worker.progressed.connect(self.onProgress)
        worker.failed.connect(self.onDescribingFailed)
        worker.finished.connect(self.onDescribingFinished)
        self.runWorker = worker
        worker.start()

    def onProgress(self, progress: IndexProgress) -> None:
        if self.sender() is not self.runWorker:
            return
        self.lastProgress = progress
        if progress.phase not in (IndexPhase.finished, IndexPhase.stopped):
            self.progressed.emit(progress)

    def onDescribingFailed(self, message: str) -> None:
        if self.sender() is self.runWorker:
            self.failed.emit(modelFailedTitle, message)

    def onDescribingFinished(self) -> None:
        if self.endRun() is None:
            return
        progress = self.lastProgress
        if progress.phase != IndexPhase.finished:  # it stopped, failed, or broke off
            progress = dataclasses.replace(progress, phase=IndexPhase.stopped)
        self.finished.emit(progress)

    def endRun(self) -> StoppableWorker | None:
        """The run's worker, if the thread that just ended is it; it is let go."""
        worker = self.sender()
        if worker is not self.runWorker or self.runWorker is None:
            return None
        self.runWorker = None
        worker.deleteLater()
        return worker

    def stop(self) -> None:
        """Stop the run: what was described is kept, and the next run carries on from there."""
        if self.runWorker is not None:
            self.runWorker.requestStop()

    # --------------------------------------------------------------- threads --

    def retire(self, worker: StoppableWorker | None) -> None:
        if worker is not None:
            worker.requestStop()
            self.retired.append(worker)

    def onWorkerFinished(self) -> None:
        """A count ended, current or retired."""
        worker = self.sender()
        if worker is self.coverageWorker:
            self.coverageWorker = None
        if worker in self.retired:
            self.retired.remove(worker)
        if isinstance(worker, StoppableWorker):
            worker.deleteLater()

    def shutDown(self, waitMilliseconds: int) -> None:
        """Stop everything and wait for the threads: one running into shutdown crashes it."""
        for worker in (self.runWorker, self.coverageWorker, *self.retired):
            if worker is not None:
                worker.requestStop()
        for worker in (self.runWorker, self.coverageWorker, *self.retired):
            if worker is not None:
                worker.wait(waitMilliseconds)
