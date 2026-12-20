"""The Search Parameters tab: every search option, and the Start Search button.

To add a search option, write a SearchSection for it and add it to
`buildSections` - the tab loads, reads and resets every section the same way.

The form is remembered between sessions: saved when a search starts, when the
search folders change, and when the app closes. The saved folders are checked
when the app opens, off the interface thread, and any that are gone are marked.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import folderCheckService, searchParametersService
from imageSearchWorkbench.services.folderCheckService import FolderCheckWorker
from imageSearchWorkbench.ui.searchParameters.dateExifSection import DateExifSection
from imageSearchWorkbench.ui.searchParameters.folderSection import FolderSection
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection
from imageSearchWorkbench.ui.searchParameters.similaritySection import SimilaritySection
from imageSearchWorkbench.ui.searchParameters.textSearchSection import TextSearchSection
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView


class SearchParametersView(ReportingView):
    tabTitle = "Search Parameters"
    # Carries a SearchParameters that has passed its checks.
    searchRequested = Signal(object)
    # The search folders as they are now, after the user changed them (added,
    # removed, replaced, cleared, or reset): results from folders no longer
    # listed are no longer asked for.
    searchFoldersChanged = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.folderCheckWorker: FolderCheckWorker | None = None
        self.folderCheckCount = 0
        self.sections = self.buildSections()
        self.folderSection.foldersChanged.connect(self.onFoldersChanged)

        content = QWidget()
        contentLayout = QVBoxLayout(content)
        for section in self.sections:
            contentLayout.addWidget(section)
        contentLayout.addStretch()

        scrollArea = QScrollArea()
        scrollArea.setWidgetResizable(True)
        scrollArea.setFrameShape(QScrollArea.Shape.NoFrame)
        scrollArea.setWidget(content)

        self.resetButton = QPushButton("Reset to Defaults")
        self.resetButton.clicked.connect(self.onReset)
        self.startSearchButton = QPushButton("Start Search")
        self.startSearchButton.setObjectName("startSearchButton")
        self.startSearchButton.setDefault(True)
        self.startSearchButton.clicked.connect(self.onStartSearch)
        buttonRow = QHBoxLayout()
        buttonRow.addWidget(self.resetButton)
        buttonRow.addStretch()
        buttonRow.addWidget(self.startSearchButton)

        layout = QVBoxLayout(self)
        layout.addWidget(scrollArea, 1)
        layout.addLayout(buttonRow)

        self.loadParameters(searchParametersService.loadParameters())

    def buildSections(self) -> list[SearchSection]:
        self.folderSection = FolderSection()
        self.dateExifSection = DateExifSection()
        self.similaritySection = SimilaritySection()
        self.textSearchSection = TextSearchSection()
        return [self.folderSection, self.dateExifSection,
                self.similaritySection, self.textSearchSection]

    def loadParameters(self, parameters: SearchParameters) -> None:
        for section in self.sections:
            section.loadFrom(parameters)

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
        self.folderSection.shutDown(waitMilliseconds)
        if self.folderCheckWorker is not None:
            # A thread running into interpreter shutdown turns a clean exit into a crash.
            self.folderCheckWorker.wait(waitMilliseconds)

    def onFoldersChanged(self) -> None:
        self.saveParameters()
        self.searchFoldersChanged.emit(self.folderSection.folders())

    def onReset(self) -> None:
        self.loadParameters(SearchParameters())
        self.reportStatus("Search parameters reset to their defaults.")
        self.searchFoldersChanged.emit(self.folderSection.folders())  # the defaults have none

    def onStartSearch(self) -> None:
        parameters = self.parameters()
        problems = searchParametersService.problemsWith(parameters)
        if problems:
            # Guidance, not a failure: it stays on the status bar.
            more = f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""
            self.reportStatus(problems[0] + more)
            return
        searchParametersService.saveParameters(parameters)
        self.searchRequested.emit(parameters)
