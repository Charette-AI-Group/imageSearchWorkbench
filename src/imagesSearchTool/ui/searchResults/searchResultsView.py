"""The Search Results tab.

For now it shows what was asked for and an empty results list: the search
engines are still to be built. When they are, they run off the interface
thread and fill `resultsList` as matches arrive.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QListWidget, QVBoxLayout, QWidget

from imagesSearchTool.models.searchParameters import SearchParameters
from imagesSearchTool.services import searchParametersService
from imagesSearchTool.ui.widgets.reportingView import ReportingView

noSearchYet = "No search has been run yet. Set up a search on the Search Parameters tab."
notBuiltYet = "Searching is not built yet - matching images will be listed here."


class SearchResultsView(ReportingView):
    tabTitle = "Search Results"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.summaryLabel = QLabel(noSearchYet)
        self.summaryLabel.setObjectName("summaryLabel")
        self.summaryLabel.setWordWrap(True)
        self.resultsList = QListWidget()
        self.resultsList.setObjectName("resultsList")

        layout = QVBoxLayout(self)
        layout.addWidget(self.summaryLabel)
        layout.addWidget(self.resultsList, 1)

    def showSearch(self, parameters: SearchParameters) -> None:
        lines = searchParametersService.describe(parameters)
        self.summaryLabel.setText(
            "<b>Searching for</b><ul>"
            + "".join(f"<li>{line.replace('<', '&lt;')}</li>" for line in lines)
            + f"</ul><i>{notBuiltYet}</i>"
        )
        self.resultsList.clear()
        self.reportStatus(notBuiltYet)
