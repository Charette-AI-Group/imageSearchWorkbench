"""The Search Parameters tab: every search option, and the Start Search button.

To add a search option, write a SearchSection for it and add it to
`buildSections` - the tab loads, reads and resets every section the same way.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from imagesSearchTool.models.searchParameters import SearchParameters
from imagesSearchTool.services import searchParametersService
from imagesSearchTool.ui.searchParameters.dateExifSection import DateExifSection
from imagesSearchTool.ui.searchParameters.folderSection import FolderSection
from imagesSearchTool.ui.searchParameters.searchSection import SearchSection
from imagesSearchTool.ui.searchParameters.similaritySection import SimilaritySection
from imagesSearchTool.ui.searchParameters.textSearchSection import TextSearchSection
from imagesSearchTool.ui.widgets.reportingView import ReportingView


class SearchParametersView(ReportingView):
    tabTitle = "Search Parameters"
    # Carries a SearchParameters that has passed its checks.
    searchRequested = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.sections = self.buildSections()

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

    def onReset(self) -> None:
        self.loadParameters(SearchParameters())
        self.reportStatus("Search parameters reset to their defaults.")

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
