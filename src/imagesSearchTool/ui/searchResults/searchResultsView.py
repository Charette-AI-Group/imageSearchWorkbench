"""The Search Results tab: a film strip of what was found, beside what was asked for.

The strip is a column down the left of the tab, as tall as the tab, so a long
list of results has the most room the window can give it.

The search and the thumbnails each run on their own thread (services/
searchWorkers.py). A new search stops the previous one; results from a worker
that is no longer current are dropped, so a slow old search can never paint
over a newer one. Double-clicking an image opens it in the system's default
viewer.
"""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from imagesSearchTool import appConfig
from imagesSearchTool.models.searchOutcome import SearchOutcome
from imagesSearchTool.models.searchParameters import SearchParameters
from imagesSearchTool.services import searchParametersService
from imagesSearchTool.services.searchWorkers import (
    SearchWorker,
    StoppableWorker,
    ThumbnailWorker,
)
from imagesSearchTool.ui.widgets.filmStrip import FilmStrip
from imagesSearchTool.ui.widgets.reportingView import ReportingView

noSearchYet = "No search has been run yet. Set up a search on the Search Parameters tab."
openHint = "Double-click an image to open it in your default viewer."


class SearchResultsView(ReportingView):
    tabTitle = "Search Results"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.searchWorker: SearchWorker | None = None
        self.thumbnailWorker: ThumbnailWorker | None = None
        # Stopped workers are kept referenced until their threads have ended.
        self.retiredWorkers: list[StoppableWorker] = []
        self.criteriaLines: list[str] = []

        self.summaryLabel = QLabel(noSearchYet)
        self.summaryLabel.setObjectName("summaryLabel")
        self.summaryLabel.setWordWrap(True)
        self.summaryLabel.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.filmStrip = FilmStrip(appConfig.filmStripMinThumbnail, appConfig.thumbnailLoadSize)
        self.filmStrip.setObjectName("filmStrip")
        self.filmStrip.imageActivated.connect(self.openImage)
        self.filmStrip.hide()

        summaryColumn = QVBoxLayout()
        summaryColumn.addWidget(self.summaryLabel)
        summaryColumn.addStretch()

        layout = QHBoxLayout(self)
        layout.addWidget(self.filmStrip)
        layout.addLayout(summaryColumn, 1)

    # ------------------------------------------------------------ search --

    def showSearch(self, parameters: SearchParameters) -> None:
        """Start a search for `parameters`, stopping any search still running."""
        self.stopWorkers()
        self.criteriaLines = searchParametersService.describe(parameters)
        self.filmStrip.setImages([])
        self.filmStrip.hide()
        self.setSummary("<i>Searching...</i>")
        self.reportStatus("Searching...")
        worker = SearchWorker(parameters, parent=self)
        worker.searchFinished.connect(self.onSearchFinished)
        worker.finished.connect(self.onWorkerFinished)
        self.searchWorker = worker
        worker.start()

    def onSearchFinished(self, outcome: SearchOutcome) -> None:
        if self.sender() is not self.searchWorker or outcome.stopped:
            return  # an older search, superseded by a newer one
        self.searchWorker = None
        self.filmStrip.setImages(outcome.images)
        self.filmStrip.setVisible(bool(outcome.images))
        self.setSummary(self.outcomeHtml(outcome))
        self.reportStatus(self.outcomeStatus(outcome))
        if outcome.images:
            worker = ThumbnailWorker(outcome.images, appConfig.thumbnailLoadSize, parent=self)
            worker.thumbnailReady.connect(self.onThumbnailReady)
            worker.finished.connect(self.onWorkerFinished)
            self.thumbnailWorker = worker
            worker.start()

    def onThumbnailReady(self, index: int, image: QImage) -> None:
        if self.sender() is self.thumbnailWorker:
            self.filmStrip.setThumbnail(index, image)

    def onWorkerFinished(self) -> None:
        worker = self.sender()
        if worker is self.thumbnailWorker:
            self.thumbnailWorker = None
        if worker in self.retiredWorkers:
            self.retiredWorkers.remove(worker)
        if worker is not self.searchWorker and worker is not None:
            worker.deleteLater()

    def isBusy(self) -> bool:
        return self.searchWorker is not None or self.thumbnailWorker is not None

    def stopWorkers(self) -> None:
        for worker in (self.searchWorker, self.thumbnailWorker):
            if worker is not None:
                worker.requestStop()
                self.retiredWorkers.append(worker)
        self.searchWorker = None
        self.thumbnailWorker = None

    def shutDown(self, waitMilliseconds: int) -> None:
        """Called as the app closes: threads must end before the interpreter does."""
        self.stopWorkers()
        for worker in list(self.retiredWorkers):
            worker.wait(waitMilliseconds)

    # ----------------------------------------------------------- summary --

    def setSummary(self, footer: str) -> None:
        items = "".join(f"<li>{html.escape(line)}</li>" for line in self.criteriaLines)
        self.summaryLabel.setText(f"<b>Searching for</b><ul>{items}</ul>{footer}")

    def outcomeHtml(self, outcome: SearchOutcome) -> str:
        parts = [f"<b>{html.escape(self.outcomeStatus(outcome))}</b>"]
        if outcome.images:
            parts.append(html.escape(openHint))
        if outcome.notApplied:
            parts.append("<i>Not applied yet (still being developed): "
                         + html.escape(", ".join(outcome.notApplied)) + "</i>")
        if outcome.unreadableFolders:
            parts.append("<i>Could not read: " + html.escape(
                ", ".join(str(path) for path in outcome.unreadableFolders)) + "</i>")
        return "<br>".join(parts)

    @staticmethod
    def outcomeStatus(outcome: SearchOutcome) -> str:
        if not outcome.matchedCount:
            return "No images matched the search."
        found = (f"Found {outcome.matchedCount} image"
                 f"{'' if outcome.matchedCount == 1 else 's'}.")
        if outcome.truncated:
            found += f" Showing the first {len(outcome.images)}."
        return found

    # -------------------------------------------------------------- open --

    def openImage(self, path: Path) -> None:
        """Hand the image to whatever the system opens that kind of file with."""
        if not path.is_file():
            self.reportError("Open Image", f"The image is no longer there:\n\n{path}\n\n"
                             "It may have been moved or deleted since the search. "
                             "Run the search again to refresh the results.")
            return
        if QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.reportStatus(f"Opened {path.name} in your default viewer.")
        else:
            self.reportError("Open Image", f"No program opened the image:\n\n{path}\n\n"
                             "Check that a default app is set for "
                             f"{path.suffix or 'this kind of'} files in Windows Settings "
                             "> Apps > Default apps.")
