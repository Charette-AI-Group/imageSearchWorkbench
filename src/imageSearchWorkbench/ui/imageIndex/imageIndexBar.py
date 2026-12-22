"""The image index, in step 2: how many images are indexed, and indexing the rest.

Shown under the options of the searches that compare what images show. It
says how many images in the search folders are indexed, and Index Images
indexes the others - downloading the AI model first, once the user agrees.
The index holds numbers, not words, so the box says "index" where the code
says "describe": a picture's vectors are its description (indexStore).
While Describe It is chosen, the box also says whether the model's text half
is here, and Index Images downloads it too. The run goes on in the
background, here with its progress and Stop; stopped, the next run carries
on where it stopped. A run in progress stays shown even when another kind of
search is chosen, so it can be followed and stopped.
"""

from __future__ import annotations

import dataclasses

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QShowEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.imageIndex import (
    IndexCoverage,
    IndexPhase,
    IndexProgress,
    ModelFile,
)
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.imageIndex import indexText
from imageSearchWorkbench.services.imageIndex.imageIndexer import ImageIndexer
from imageSearchWorkbench.ui.widgets.textTones import setTone, toneLabel

barTitle = "Image Index"
barHint = ("Searches by AI Image Embeddings, and Describe It, compare what images show. An AI "
           "model on this computer looks at each image once and keeps a fingerprint of what it "
           "shows, made of numbers rather than words; later, only new or changed images are "
           "indexed.")
countingText = "Counting the images indexed..."
notCountedText = "The images indexed could not be counted."
chooseFolderFirst = "Choose a folder to search first, in step 1."
stoppingText = "Stopping, once this image is indexed..."
downloadTitle = "Download the AI Model?"
barStyle = """
QFrame#imageIndexBar {
    border: 1px solid palette(mid); border-radius: 6px; background: palette(alternate-base);
}
"""
progressSteps = 1000  # the bar's range while the total is known


class ImageIndexBar(QFrame):
    statusMessage = Signal(str)  # how a run went, for the status bar
    errorMessage = Signal(str, str)  # title and message, for a dialog

    def __init__(self, indexer: ImageIndexer | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("imageIndexBar")
        self.setStyleSheet(barStyle)
        self.indexer = indexer or ImageIndexer()
        self.indexer.setParent(self)
        self.indexer.coverageCounted.connect(self.onCoverageCounted)
        self.indexer.progressed.connect(self.onProgress)
        self.indexer.finished.connect(self.onRunFinished)
        self.indexer.failed.connect(self.onRunFailed)
        self.indexer.coverageFailed.connect(self.onCoverageFailed)
        self.wanted = False
        self.withText = False  # Describe It is chosen: it needs the text half too
        self.coverage: IndexCoverage | None = None  # the last counted, for countedFolder
        self.runFailed = False  # the dialog said how; the status bar need not
        self.folder = FolderCriteria()
        self.countedFolder: FolderCriteria | None = None  # what the coverage shown is for
        self.buildControls()
        self.setVisible(False)

    def buildControls(self) -> None:
        self.titleLabel = QLabel(barTitle)
        bold = QFont(self.titleLabel.font())
        bold.setBold(True)
        self.titleLabel.setFont(bold)
        self.hintLabel = toneLabel(barHint, "muted", wrap=True)
        self.coverageLabel = toneLabel("", "normal", wrap=True)
        self.coverageLabel.setObjectName("indexCoverageLabel")
        self.progressBar = QProgressBar()
        self.progressBar.setTextVisible(False)
        self.progressBar.setMaximumHeight(8)
        self.progressLabel = toneLabel("", "normal", wrap=True)
        self.progressLabel.setObjectName("indexProgressLabel")
        self.indexButton = QPushButton("Index Images")
        self.indexButton.setObjectName("indexImagesButton")
        self.indexButton.clicked.connect(self.onIndexClicked)
        self.stopButton = QPushButton("Stop")
        self.stopButton.setObjectName("stopIndexingButton")
        self.stopButton.clicked.connect(self.onStopClicked)

        statusRow = QHBoxLayout()
        statusColumn = QVBoxLayout()
        statusColumn.setSpacing(4)
        statusColumn.addWidget(self.coverageLabel)
        statusColumn.addWidget(self.progressLabel)
        statusColumn.addWidget(self.progressBar)
        statusRow.addLayout(statusColumn, 1)
        statusRow.addWidget(self.indexButton)
        statusRow.addWidget(self.stopButton)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.addWidget(self.titleLabel)
        layout.addWidget(self.hintLabel)
        layout.addLayout(statusRow)
        self.showIdle()

    # ------------------------------------------------------------- showing --

    def setWanted(self, wanted: bool, withText: bool = False) -> None:
        """Whether the chosen search needs the images indexed; a run shows regardless.

        `withText`: it is Describe It, which needs the model's text half too.
        """
        self.wanted = wanted
        if withText != self.withText:
            self.withText = withText
            self.showCoverage()
        self.updateVisibility()

    def updateVisibility(self) -> None:
        self.setVisible(self.wanted or self.indexer.isBusy())
        self.countIfOutOfDate()

    def setFolder(self, folder: FolderCriteria) -> None:
        """The search folders as the form has them now; the count follows when shown."""
        self.folder = dataclasses.replace(folder, folders=list(folder.folders))
        self.countIfOutOfDate()

    def imagesChanged(self) -> None:
        """Images were rotated or deleted: count again, now if on screen, else once it is."""
        self.countedFolder = None
        if self.isVisible():
            self.countIfOutOfDate()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.countIfOutOfDate()

    def countIfOutOfDate(self) -> None:
        """Count again if shown and the count is of other folders: hidden, it waits."""
        if not self.isHidden() and self.countedFolder != self.folder:
            self.countCoverage()

    def countCoverage(self) -> None:
        self.countedFolder = dataclasses.replace(self.folder, folders=list(self.folder.folders))
        self.coverage = None
        if not self.folder.folders:
            self.coverageLabel.setText(chooseFolderFirst)
            setTone(self.coverageLabel, "muted")
            return
        if not self.indexer.isBusy():
            self.coverageLabel.setText(countingText)
            setTone(self.coverageLabel, "muted")
        self.indexer.countCoverage(self.countedFolder)

    def onCoverageCounted(self, coverage: IndexCoverage) -> None:
        self.coverage = coverage
        self.showCoverage()

    def showCoverage(self) -> None:
        """Say the last count, and what Index Images would download; nothing while counting."""
        if self.coverage is None:
            return
        textMissing = [file for file in self.indexer.missingFiles(self.withText)
                       if file != self.indexer.model.imageFile]
        self.coverageLabel.setText(indexText.describeCoverage(
            self.coverage, self.indexer.model, self.indexer.isInstalled(), textMissing))
        setTone(self.coverageLabel, "normal")

    def onCoverageFailed(self, title: str, message: str) -> None:
        self.coverageLabel.setText(notCountedText)
        setTone(self.coverageLabel, "muted")
        self.errorMessage.emit(title, message)

    def showIdle(self) -> None:
        for widget in (self.progressBar, self.progressLabel, self.stopButton):
            widget.setVisible(False)
        self.coverageLabel.setVisible(True)
        self.indexButton.setVisible(True)
        self.stopButton.setEnabled(True)

    def showRunning(self) -> None:
        self.coverageLabel.setVisible(False)
        self.indexButton.setVisible(False)
        for widget in (self.progressBar, self.progressLabel, self.stopButton):
            widget.setVisible(True)
        self.progressBar.setRange(0, 0)  # busy, until there is a total
        self.progressLabel.setText(indexText.describeProgress(IndexProgress(IndexPhase.listing)))

    # ---------------------------------------------------------------- runs --

    def onIndexClicked(self) -> None:
        if not self.folder.folders:
            self.statusMessage.emit(chooseFolderFirst)
            return
        missing = self.indexer.missingFiles(self.withText)
        if missing and not self.confirmDownload(missing):
            return
        self.runFailed = False
        self.showRunning()
        self.indexer.describe(self.folder, self.withText)

    def confirmDownload(self, files: list[ModelFile]) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, downloadTitle,
                          indexText.downloadQuestion(self.indexer.model, files), parent=self)
        download = box.addButton("Download", QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(download)
        box.exec()
        return box.clickedButton() is download

    def onProgress(self, progress: IndexProgress) -> None:
        if self.stopButton.isEnabled():
            self.progressLabel.setText(indexText.describeProgress(progress))
        if progress.total and progress.phase in (IndexPhase.downloading, IndexPhase.describing):
            self.progressBar.setRange(0, progressSteps)
            self.progressBar.setValue(progress.done * progressSteps // progress.total)
        else:
            self.progressBar.setRange(0, 0)

    def onStopClicked(self) -> None:
        self.stopButton.setEnabled(False)
        self.progressLabel.setText(stoppingText)
        self.indexer.stop()

    def onRunFailed(self, title: str, message: str) -> None:
        self.runFailed = True
        self.errorMessage.emit(title, message)

    def onRunFinished(self, progress: IndexProgress) -> None:
        self.showIdle()
        if not self.runFailed:
            self.statusMessage.emit(indexText.describeOutcome(progress))
        self.countedFolder = None  # the run changed what is indexed: count again when shown
        self.updateVisibility()

    def shutDown(self, waitMilliseconds: int) -> None:
        self.indexer.shutDown(waitMilliseconds)
