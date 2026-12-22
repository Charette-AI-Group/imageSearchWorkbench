"""The Search Parameters tab: three numbered steps, and the Start Search button.

1. Where to Look: the search folders.
2. What to Look For: File Name Contains, then one kind of search.
3. Narrow It Down: optional filters by date, camera and location.

The status bar says what the search will do, or what it still needs, after
every change, and again on coming back to the tab; the room beside the
buttons is kept free. Under File Name Contains, a count says how many images
the name keeps; the count, and the number of images the sentence gives, are
worked out off the interface thread by NameCounter, once changes pause. When
the number arrives, the sentence is said again only if it is still the last
thing this tab said, so it never covers a folder warning or other news.

A picture dropped on the tab from File Explorer becomes the picture Like an
Image looks for (droppedPicture). Find Copies of This Image, on the Search
Results tab, comes here as findCopiesOf: the same, at least as alike as the
default, and searched at once.

parametersChanged sends the form as it is after every change, so the Search
Results tab can say when what it shows is no longer what the form asks for.

To add a search option, put its control in the step it belongs to; to add a
step, write a SearchSection and add it to `buildSections` - the tab loads,
reads and resets every section the same way.

The form is remembered between sessions: saved when a search starts, when the
search folders change, and when the app closes. The saved folders are checked
when the app opens, off the interface thread, and any that are gone are marked.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QShowEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchParameters, SimilarityCriteria
from imageSearchWorkbench.services import (
    folderCheckService,
    recentNamesService,
    searchParametersService,
    searchSummaryService,
)
from imageSearchWorkbench.services.folderCheckService import FolderCheckWorker
from imageSearchWorkbench.services.nameCountService import (
    NameCount,
    NameCounter,
    describeNameCount,
)
from imageSearchWorkbench.services.statusText import joinStatus
from imageSearchWorkbench.ui.searchParameters.fileNameBox import countingText
from imageSearchWorkbench.ui.searchParameters.folderSection import FolderSection
from imageSearchWorkbench.ui.searchParameters.lookForSection import LookForSection
from imageSearchWorkbench.ui.searchParameters.narrowSection import NarrowSection
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection
from imageSearchWorkbench.ui.widgets.imagePathEdit import droppedPicture
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView

resetText = "Search parameters reset to their defaults."


class SearchParametersView(ReportingView):
    tabTitle = "Search Parameters"
    # Carries a SearchParameters that has passed its checks.
    searchRequested = Signal(object)
    # The search folders as they are now, after the user changed them (added,
    # removed, replaced, cleared, or reset): results from folders no longer
    # listed are no longer asked for.
    searchFoldersChanged = Signal(list)
    # The form as it is now, a SearchParameters, after every change: the results tab
    # says when what it shows is no longer what the form asks for.
    parametersChanged = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.folderCheckWorker: FolderCheckWorker | None = None
        self.folderCheckCount = 0
        self.loading = False
        self.summary = ""  # what the search will do, or still needs, in a sentence
        self.lastStatus = ""  # the last message this tab put on the status bar
        self.sections = self.buildSections()
        self.folderSection.foldersChanged.connect(self.onFoldersChanged)
        self.lookForSection.submitted.connect(self.onStartSearch)
        self.lookForSection.nameBox.manualRequested.connect(self.showManual)
        self.lookForSection.indexBar.statusMessage.connect(self.reportStatus)
        self.lookForSection.indexBar.errorMessage.connect(self.reportError)
        for section in self.sections:
            section.changed.connect(self.onFormChanged)

        self.nameCounter = NameCounter(self)
        self.nameCounter.counted.connect(self.onNameCounted)
        self.countTimer = QTimer(self)
        self.countTimer.setSingleShot(True)
        self.countTimer.setInterval(appConfig.nameCountPauseMilliseconds)
        self.countTimer.timeout.connect(self.requestNameCount)

        content = QWidget()
        contentLayout = QVBoxLayout(content)
        contentLayout.setSpacing(12)
        for section in self.sections:
            contentLayout.addWidget(section)
        contentLayout.addStretch(1)  # the room left goes below the steps, not into them

        self.scrollArea = scrollArea = QScrollArea()
        scrollArea.setWidgetResizable(True)
        scrollArea.setFrameShape(QScrollArea.Shape.NoFrame)
        scrollArea.setWidget(content)
        self.setAcceptDrops(True)  # a picture, for Like an Image

        self.resetButton = QPushButton("Reset to Defaults")
        self.resetButton.clicked.connect(self.onReset)
        self.startSearchButton = QPushButton("Start Search")
        self.startSearchButton.setObjectName("startSearchButton")
        self.startSearchButton.setDefault(True)
        self.startSearchButton.setMinimumHeight(
            self.startSearchButton.sizeHint().height() + 8)
        self.startSearchButton.clicked.connect(self.onStartSearch)
        buttonRow = QHBoxLayout()
        buttonRow.setSpacing(12)
        buttonRow.addWidget(self.resetButton)
        buttonRow.addStretch(1)  # free: news goes to the status bar
        buttonRow.addWidget(self.startSearchButton)

        layout = QVBoxLayout(self)
        layout.addWidget(scrollArea, 1)
        layout.addLayout(buttonRow)

        self.loadParameters(searchParametersService.loadParameters())

    def buildSections(self) -> list[SearchSection]:
        self.folderSection = FolderSection()
        self.lookForSection = LookForSection()
        self.narrowSection = NarrowSection()
        return [self.folderSection, self.lookForSection, self.narrowSection]

    def loadParameters(self, parameters: SearchParameters) -> None:
        self.loading = True
        for section in self.sections:
            section.loadFrom(parameters)
        self.loading = False
        self.refreshSummary()
        self.requestNameCount()
        self.parametersChanged.emit(self.parameters())

    def onFormChanged(self) -> None:
        if self.loading:
            return  # once, when everything is in place
        self.refreshSummary()
        self.reportStatus(self.summary)
        self.countTimer.start()
        self.parametersChanged.emit(self.parameters())

    def refreshSummary(self) -> None:
        parameters = self.parameters()
        total = self.nameCounter.totalFor(parameters.folder)
        self.summary = searchSummaryService.summarize(parameters, total)

    def reportStatus(self, message: str) -> None:
        self.lastStatus = message
        super().reportStatus(message)

    def showEvent(self, event: QShowEvent) -> None:
        """Coming back to the tab: the bar may hold another tab's news; say what this one does."""
        super().showEvent(event)
        self.reportStatus(self.summary)

    def requestNameCount(self) -> None:
        """Count the images File Name Contains keeps, unless that is done or under way."""
        self.countTimer.stop()
        parameters = self.parameters()
        self.lookForSection.indexBar.setFolder(parameters.folder)
        if not parameters.folder.folders:
            self.lookForSection.nameBox.showCount("")
            return
        self.nameCounter.want(parameters.folder, parameters.fileNameText)
        if self.nameCounter.lastCount is None:
            self.lookForSection.nameBox.showCount(countingText)

    def onNameCounted(self, count: NameCount) -> None:
        self.lookForSection.nameBox.showCount(describeNameCount(count))
        before = self.summary
        self.refreshSummary()
        # With its image count now; but never over other news, nor from a hidden tab.
        if self.summary != before and self.lastStatus == before and self.isVisible():
            self.reportStatus(self.summary)

    def parameters(self) -> SearchParameters:
        """What the form says now."""
        parameters = SearchParameters()
        for section in self.sections:
            section.applyTo(parameters)
        return parameters

    def saveParameters(self) -> None:
        """Remember the form as it is now, whether or not it would pass its checks."""
        searchParametersService.saveParameters(self.parameters())

    def checkFolders(self) -> None:
        """Look for the listed folders off the interface thread; marks the missing ones."""
        folders = self.folderSection.folders()
        if not folders or self.folderCheckWorker is not None:
            return
        self.folderCheckCount = len(folders)
        worker = FolderCheckWorker(folders, parent=self)
        # A bound method of this view, not a lambda: Qt then queues the result
        # onto the interface thread instead of running it on the worker's.
        worker.checked.connect(self.onFoldersChecked)
        worker.finished.connect(self.onFolderCheckFinished)
        self.folderCheckWorker = worker
        worker.start()

    def onFoldersChecked(self, missing: list[Path]) -> None:
        self.folderSection.markMissing(missing)
        self.reportStatus(folderCheckService.describeCheck(self.folderCheckCount, len(missing)))

    def onFolderCheckFinished(self) -> None:
        if self.folderCheckWorker is not None:
            self.folderCheckWorker.deleteLater()
            self.folderCheckWorker = None

    def shutDown(self, waitMilliseconds: int) -> None:
        """Called as the app closes: keep the form, and let a check or count in flight end."""
        self.saveParameters()
        self.countTimer.stop()
        self.folderSection.shutDown(waitMilliseconds)
        self.nameCounter.shutDown(waitMilliseconds)
        # Describing images stops between images, and a download between chunks.
        self.lookForSection.indexBar.shutDown(max(waitMilliseconds,
                                                  appConfig.indexStopWaitMilliseconds))
        if self.folderCheckWorker is not None:
            # A thread running into interpreter shutdown turns a clean exit into a crash.
            self.folderCheckWorker.wait(waitMilliseconds)

    def onFoldersChanged(self) -> None:
        self.saveParameters()
        self.searchFoldersChanged.emit(self.folderSection.folders())

    def onReset(self) -> None:
        self.loadParameters(SearchParameters())
        self.reportStatus(joinStatus(resetText, self.summary))
        self.searchFoldersChanged.emit(self.folderSection.folders())  # the defaults have none

    def usePicture(self, picture: Path, atLeastPercent: int | None = None) -> None:
        """Make the search Like an Image, for `picture`, and bring step 2 into view."""
        self.lookForSection.usePicture(picture, atLeastPercent)
        self.scrollArea.ensureWidgetVisible(self.lookForSection.similarityPanel)

    def findCopiesOf(self, picture: Path) -> None:
        """Search the folders for copies of `picture` now, from the Search Results tab."""
        self.usePicture(picture, SimilarityCriteria().thresholdPercent)
        self.onStartSearch()

    def onImageDeleted(self, image: Path) -> None:
        """Deleted from the Search Results tab: the counts here are one less."""
        self.folderSection.counter.imageDeleted(image)
        self.nameCounter.imageDeleted(image)
        self.lookForSection.indexBar.imagesChanged()

    def onImageRotated(self) -> None:
        """Rotated on the Search Results tab: as a changed file, it is to be indexed again."""
        self.lookForSection.indexBar.imagesChanged()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if droppedPicture(event.mimeData()) is not None:
            event.acceptProposedAction()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if droppedPicture(event.mimeData()) is not None:
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        picture = droppedPicture(event.mimeData())
        if picture is not None:
            event.acceptProposedAction()
            self.usePicture(picture)

    def onStartSearch(self) -> None:
        parameters = self.parameters()
        problems = searchParametersService.problemsWith(parameters)
        if problems:
            # Guidance, not a failure: it stays on the status bar.
            more = f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""
            self.reportStatus(problems[0] + more)
            return
        searchParametersService.saveParameters(parameters)
        if parameters.fileNameText:
            recentNamesService.rememberName(parameters.fileNameText)
        self.searchRequested.emit(parameters)
