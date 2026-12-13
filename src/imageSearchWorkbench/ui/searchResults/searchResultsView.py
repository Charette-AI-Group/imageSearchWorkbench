"""The Search Results tab: what was asked for, and a film strip of what was found.

A vertical strip (the default) has the summary on top and takes the whole
width of the tab below it, so each image is as wide as the panel. A
horizontal strip has the summary on its left. The direction is
appConfig.filmStripOrientation.

The search and the thumbnails each run on their own thread (services/
searchWorkers.py). Thumbnails are read when the strip asks for them, which is
when they are on screen or about to be. A new search stops the previous one; results from a worker
that is no longer current are dropped, so a slow old search can never paint
over a newer one. Double-clicking an image opens it in the system's default
viewer.

A name edited in the strip is renamed here, on a background task, since a
slow drive should not freeze the window. A rename that fails is a failure,
so it goes to a dialog with the reason; a name given up on is only noted.
"""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import searchParametersService
from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.services.renameService import describeRenameError, renameFile
from imageSearchWorkbench.services.searchWorkers import (
    SearchWorker,
    StoppableWorker,
    ThumbnailLoader,
)
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView

noSearchYet = "No search has been run yet. Set up a search on the Search Parameters tab."
openHint = ("Double-click an image to open it in your default viewer. "
            "To rename one, click the name of the selected image, or press F2.")


class SearchResultsView(ReportingView):
    tabTitle = "Search Results"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.searchWorker: SearchWorker | None = None
        self.thumbnailLoader: ThumbnailLoader | None = None
        # Stopped workers are kept referenced until their threads have ended.
        self.retiredWorkers: list[StoppableWorker] = []
        self.criteriaLines: list[str] = []
        self.renames = TaskRunner(self)

        self.summaryLabel = QLabel(noSearchYet)
        self.summaryLabel.setObjectName("summaryLabel")
        self.summaryLabel.setWordWrap(True)
        self.summaryLabel.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        orientation = (Qt.Orientation.Horizontal
                       if appConfig.filmStripOrientation == "horizontal"
                       else Qt.Orientation.Vertical)
        self.filmStrip = FilmStrip(
            appConfig.filmStripMinThumbnail, appConfig.thumbnailLoadSize, orientation,
            appConfig.thumbnailMemoryMegabytes * 1024 * 1024 // 4,
        )
        self.filmStrip.setObjectName("filmStrip")
        self.filmStrip.imageActivated.connect(self.openImage)
        self.filmStrip.thumbnailsWanted.connect(self.onThumbnailsWanted)
        self.filmStrip.renameRequested.connect(self.renameImage)
        self.filmStrip.renameAbandoned.connect(self.onRenameAbandoned)
        self.filmStrip.hide()
        self.setLayout(self.buildLayout())

    def buildLayout(self) -> QBoxLayout:
        if self.filmStrip.isVertical():
            # Summary on top, strip below as wide as the tab.
            layout: QBoxLayout = QVBoxLayout()
            layout.addWidget(self.summaryLabel)
            layout.addWidget(self.filmStrip, 1)
            layout.addStretch(0)
            return layout
        # Summary on the left, the row beside it, both at the top of the tab.
        self.summaryLabel.setMaximumWidth(appConfig.resultsSummaryWidth)
        row = QHBoxLayout()
        row.addWidget(self.summaryLabel)
        row.addWidget(self.filmStrip, 1, Qt.AlignmentFlag.AlignTop)
        layout = QVBoxLayout()
        layout.addLayout(row)
        layout.addStretch(1)
        return layout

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
            loader = ThumbnailLoader(outcome.images, parent=self)
            loader.thumbnailReady.connect(self.onThumbnailReady)
            loader.finished.connect(self.onWorkerFinished)
            self.thumbnailLoader = loader
            loader.start()
            self.filmStrip.requestVisibleThumbnails()

    def onThumbnailsWanted(self, rows: list[int], width: int, height: int) -> None:
        if self.thumbnailLoader is not None:
            self.thumbnailLoader.want(rows, width, height)

    def onThumbnailReady(self, index: int, width: int, height: int, image: QImage) -> None:
        if self.sender() is self.thumbnailLoader:
            self.filmStrip.setThumbnail(index, width, height, image)

    def onWorkerFinished(self) -> None:
        worker = self.sender()
        if worker in self.retiredWorkers:
            self.retiredWorkers.remove(worker)
        if worker is not self.searchWorker and worker is not None:
            worker.deleteLater()

    def isSearching(self) -> bool:
        """True while the folders are being searched (thumbnails load on as needed after)."""
        return self.searchWorker is not None

    def stopWorkers(self) -> None:
        for worker in (self.searchWorker, self.thumbnailLoader):
            if worker is not None:
                worker.requestStop()
                self.retiredWorkers.append(worker)
        self.searchWorker = None
        self.thumbnailLoader = None

    def shutDown(self, waitMilliseconds: int) -> None:
        """Called as the app closes: threads must end before the interpreter does."""
        self.stopWorkers()
        self.renames.shutDown(waitMilliseconds)
        self.filmStrip.shutDown(waitMilliseconds)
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

    # ------------------------------------------------------------ rename --

    def renameImage(self, row: int, newStem: str) -> None:
        """Rename the image at `row` to `newStem`, keeping its extension."""
        path = self.filmStrip.imagePath(row)
        if path is None:
            return
        self.reportStatus(f"Renaming {path.name}...")
        self.renames.run(lambda: renameFile(path, newStem),
                         lambda renamed: self.onRenamed(row, path, renamed),
                         lambda error: self.onRenameFailed(path, newStem, error))

    def onRenamed(self, row: int, old: Path, new: Path) -> None:
        if self.filmStrip.imagePath(row) == old:  # still the same results
            self.filmStrip.setImagePath(row, new)
        if new != old:
            self.reportStatus(f"Renamed {old.name} to {new.name}.")

    def onRenameFailed(self, path: Path, newStem: str, error: Exception) -> None:
        self.reportError("Rename Image", describeRenameError(error, path, newStem))

    def onRenameAbandoned(self, problem: str) -> None:
        self.reportStatus(f"Not renamed: {problem}")
