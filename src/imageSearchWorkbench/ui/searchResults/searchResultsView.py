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

Every image found is kept (paths only, up to appConfig.maxListedResults), but
the strip shows one page of appConfig.imagesPerPage at a time, so it stays
quick however many matched. A PageBar under it goes from page to page, as the
numbers under a web search's results do; each page gets its own thumbnail
loader. The status bar says which image is on screen, counted in all of them
(image 602 of 1,298), as you scroll and from page to page.

Results belong to the folders they were found in. When a search folder is
removed, its images are taken off (keepFolders), unless a folder still
listed holds them too; when the list is emptied, the results are cleared.

A name edited in the strip is renamed here, on a background task, since a
slow drive should not freeze the window. A rename that fails is a failure,
so it goes to a dialog with the reason; a name given up on is only noted.
"""

from __future__ import annotations

import dataclasses
import html
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QShowEvent
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import FolderCriteria, SearchParameters
from imageSearchWorkbench.services import searchParametersService
from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.services.imageSearchService import imagesStillIn
from imageSearchWorkbench.services.renameService import describeRenameError, renameFile
from imageSearchWorkbench.services.resultPagesService import (
    clampPage,
    describePage,
    describeView,
    pageCount,
    pageSlice,
)
from imageSearchWorkbench.services.searchWorkers import (
    SearchWorker,
    StoppableWorker,
    ThumbnailLoader,
)
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip
from imageSearchWorkbench.ui.widgets.pageBar import PageBar
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView

noSearchYet = "No search has been run yet. Set up a search on the Search Parameters tab."
foldersClearedText = ("The search folders were cleared, and the results of the last search "
                      "with them. Add folders on the Search Parameters tab to search again.")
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
        self.found: list[Path] = []  # every image the search listed, in order
        self.page = 1
        self.outcome: SearchOutcome | None = None  # what the search reported
        self.searched: FolderCriteria | None = None  # the folders as they were searched
        self.folders: list[Path] = []  # the search folders now; may have lost some since
        self.takenOff = 0  # images taken off with their folders since the search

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
        self.filmStrip.viewChanged.connect(self.onViewChanged)
        self.filmStrip.hide()
        self.pageBar = PageBar()
        self.pageBar.setObjectName("pageBar")
        self.pageBar.pageChosen.connect(self.onPageChosen)
        self.pageBar.hide()
        self.setLayout(self.buildLayout())

    def buildLayout(self) -> QBoxLayout:
        if self.filmStrip.isVertical():
            # Summary on top, strip below as wide as the tab.
            layout: QBoxLayout = QVBoxLayout()
            layout.addWidget(self.summaryLabel)
            layout.addWidget(self.filmStrip, 1)
            layout.addWidget(self.pageBar)
            layout.addStretch(0)
            return layout
        # Summary on the left, the row beside it, both at the top of the tab.
        self.summaryLabel.setMaximumWidth(appConfig.resultsSummaryWidth)
        column = QVBoxLayout()
        column.addWidget(self.filmStrip)
        column.addWidget(self.pageBar)
        column.addStretch(1)
        row = QHBoxLayout()
        row.addWidget(self.summaryLabel)
        row.addLayout(column, 1)
        layout = QVBoxLayout()
        layout.addLayout(row)
        layout.addStretch(1)
        return layout

    # ------------------------------------------------------------ search --

    def showSearch(self, parameters: SearchParameters) -> None:
        """Start a search for `parameters`, stopping any search still running."""
        self.stopWorkers()
        self.criteriaLines = searchParametersService.describe(parameters)
        self.found = []
        self.outcome = None
        # A copy: the folders as searched, whatever happens to the form's list later.
        self.searched = dataclasses.replace(parameters.folder,
                                            folders=list(parameters.folder.folders))
        self.folders = list(parameters.folder.folders)
        self.takenOff = 0
        self.showPage(1)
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
        self.outcome = outcome
        self.found = list(outcome.images)
        if self.searched is not None and self.folders != self.searched.folders:
            # Folders were removed while it searched: their images never show.
            kept = imagesStillIn(self.found, self.folders, self.searched.includeSubfolders)
            self.takenOff = len(self.found) - len(kept)
            self.found = kept
        self.setSummary(self.outcomeHtml(outcome))
        self.reportStatus(self.outcomeStatus(outcome))
        self.showPage(1)

    # ------------------------------------------------------------- pages --

    def pageCount(self) -> int:
        return pageCount(len(self.found), appConfig.imagesPerPage)

    def showPage(self, page: int) -> None:
        """Show page `page` of the images found in the strip, with its buttons under it."""
        perPage = appConfig.imagesPerPage
        count = self.pageCount()
        self.page = clampPage(page, count) if count else 1
        images = self.found[pageSlice(self.page, perPage)] if count else []
        self.stopThumbnails()  # its rows were the last page's
        self.filmStrip.setImages(images)
        self.filmStrip.scrollToTop()
        self.filmStrip.setVisible(bool(images))
        if count > 1:
            total = len(self.found)
            self.pageBar.setPages(self.page, count, describePage(self.page, perPage, total),
                                  widestText=f"Images {total:,}\u2013{total:,} of {total:,}")
        self.pageBar.setVisible(count > 1)
        if images:
            loader = ThumbnailLoader(images, parent=self)
            loader.thumbnailReady.connect(self.onThumbnailReady)
            loader.finished.connect(self.onWorkerFinished)
            self.thumbnailLoader = loader
            loader.start()
            self.filmStrip.requestVisibleThumbnails()

    def onPageChosen(self, page: int) -> None:
        self.showPage(page)  # the strip then says what is in view, and so the status bar

    def onViewChanged(self, first: int, last: int) -> None:
        """Say which image is on screen, numbered in everything found, not in its page."""
        if self.found and self.isVisible():
            start = pageSlice(self.page, appConfig.imagesPerPage).start
            self.reportStatus(describeView(start + first, start + last, len(self.found)))

    def showEvent(self, event: QShowEvent) -> None:
        """Coming back to the tab: the bar may hold another tab's news; say what is in view."""
        super().showEvent(event)
        viewed = self.filmStrip.rowsInView() if self.filmStrip.isVisible() else None
        if viewed is not None:
            self.onViewChanged(*viewed)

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

    def clearResults(self) -> None:
        """The search folders were cleared: what was found in them goes too.

        A search still running is stopped. With no search shown yet there is
        nothing to clear, and the tab keeps saying so.
        """
        if not self.criteriaLines:
            return
        self.stopWorkers()
        self.criteriaLines = []
        self.found = []
        self.outcome = self.searched = None
        self.folders = []
        self.takenOff = 0
        self.showPage(1)  # an empty strip, hidden, and no page buttons
        self.summaryLabel.setText(foldersClearedText)
        self.reportStatus("Search folders cleared, and the search results with them.")

    def keepFolders(self, folders: list[Path]) -> None:
        """The search folders changed: take off the images no folder still listed holds.

        An image stays while a folder left in the list - searched as these
        results were, with or without its subfolders - would find it. With no
        folders left the results are cleared. During a search, this waits for
        it to finish.
        """
        if not folders:
            self.clearResults()
            return
        if self.searched is None:
            return  # nothing searched, nothing to take off
        self.folders = list(folders)
        if self.searchWorker is None:
            self.takeOffUncovered()

    def takeOffUncovered(self) -> None:
        kept = imagesStillIn(self.found, self.folders, self.searched.includeSubfolders)
        dropped = len(self.found) - len(kept)
        if not dropped:
            return
        anchor = self.nearestKept(kept)
        self.found = kept
        self.takenOff += dropped
        if self.outcome is not None:
            self.setSummary(self.outcomeHtml(self.outcome))
        self.reportStatus(f"{dropped:,} image{'' if dropped == 1 else 's'} from removed folders "
                          f"taken off the search results; {len(kept):,} left.")
        self.showImage(anchor)

    def nearestKept(self, kept: list[Path]) -> int:
        """Where in `kept` the image in view now is, or the next one still there."""
        viewed = self.filmStrip.viewed[0] if self.filmStrip.viewed else 0
        start = pageSlice(self.page, appConfig.imagesPerPage).start + viewed
        stays = set(kept)
        later = sum(1 for image in self.found[:start] if image in stays)  # kept before it
        return min(later, max(0, len(kept) - 1))

    def showImage(self, index: int) -> None:
        """Show the page holding image `index` of all found, scrolled to it."""
        perPage = appConfig.imagesPerPage
        self.showPage(index // perPage + 1)
        self.filmStrip.scrollToRow(index % perPage)

    def isSearching(self) -> bool:
        """True while the folders are being searched (thumbnails load on as needed after)."""
        return self.searchWorker is not None

    def stopWorkers(self) -> None:
        if self.searchWorker is not None:
            self.searchWorker.requestStop()
            self.retiredWorkers.append(self.searchWorker)
        self.searchWorker = None
        self.stopThumbnails()

    def stopThumbnails(self) -> None:
        if self.thumbnailLoader is not None:
            self.thumbnailLoader.requestStop()
            self.retiredWorkers.append(self.thumbnailLoader)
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
        parts = [f"<b>{html.escape(self.outcomeStatus(outcome, len(self.found)))}</b>"]
        if self.takenOff:
            left = len(self.found)
            verb = "was" if self.takenOff == 1 else "were"
            parts.append("<i>" + html.escape(
                f"{self.takenOff:,} {verb} taken off with folders removed from the search "
                f"folders; {left:,} left.") + "</i>")
        if self.found:
            parts.append(html.escape(openHint))
        if outcome.notApplied:
            parts.append("<i>Not applied yet (still being developed): "
                         + html.escape(", ".join(outcome.notApplied)) + "</i>")
        if outcome.unreadableFolders:
            parts.append("<i>Could not read: " + html.escape(
                ", ".join(str(path) for path in outcome.unreadableFolders)) + "</i>")
        return "<br>".join(parts)

    @staticmethod
    def outcomeStatus(outcome: SearchOutcome, shown: int | None = None) -> str:
        """The search's result in a sentence; `shown` is how many are listed now, if fewer."""
        if not outcome.matchedCount:
            return "No images matched the search."
        found = (f"Found {outcome.matchedCount:,} image"
                 f"{'' if outcome.matchedCount == 1 else 's'}.")
        listed, perPage = len(outcome.images), appConfig.imagesPerPage
        shown = listed if shown is None else shown
        inPages = f"in pages of {perPage:,}" if pageCount(shown, perPage) > 1 else ""
        if outcome.truncated:
            found += f" Only the first {listed:,} are listed{', ' + inPages if inPages else ''}."
        elif inPages:
            found += f" Shown {inPages}."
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
        index = pageSlice(self.page, appConfig.imagesPerPage).start + row  # in all found
        self.reportStatus(f"Renaming {path.name}...")
        self.renames.run(lambda: renameFile(path, newStem),
                         lambda renamed: self.onRenamed(index, row, path, renamed),
                         lambda error: self.onRenameFailed(path, newStem, error))

    def onRenamed(self, index: int, row: int, old: Path, new: Path) -> None:
        """Keep the new name everywhere the old one is held: a page shown again shows it."""
        if not (index < len(self.found) and self.found[index] == old):
            # Images were taken off meanwhile, so it has moved; find it if it is still there.
            index = self.found.index(old) if old in self.found else -1
        if index >= 0:
            self.found[index] = new
        if self.filmStrip.imagePath(row) == old:  # still the same page of the same results
            self.filmStrip.setImagePath(row, new)
            if self.thumbnailLoader is not None:  # its picture may be read again later
                self.thumbnailLoader.replaceImage(row, new)
        if new != old:
            self.reportStatus(f"Renamed {old.name} to {new.name}.")

    def onRenameFailed(self, path: Path, newStem: str, error: Exception) -> None:
        self.reportError("Rename Image", describeRenameError(error, path, newStem))

    def onRenameAbandoned(self, problem: str) -> None:
        self.reportStatus(f"Not renamed: {problem}")
