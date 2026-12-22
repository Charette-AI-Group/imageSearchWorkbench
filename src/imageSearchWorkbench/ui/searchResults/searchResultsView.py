"""The Search Results tab: what was asked for, and a film strip of what was found.

A vertical strip (the default) has the summary on top and takes the whole
width of the tab below it, so each image is as wide as the panel. A
horizontal strip has the summary on its left. The direction is
appConfig.filmStripOrientation.

The search and the thumbnails each run on their own thread (services/
searchWorkers.py). Thumbnails are read when the strip asks for them, which is
when they are on screen or about to be. A new search stops the previous one; results from a worker
that is no longer current are dropped, so a slow old search can never paint
over a newer one.

Every image found is kept (paths only, up to appConfig.maxListedResults), but
the strip shows one page of appConfig.imagesPerPage at a time, so it stays
quick however many matched. A PageBar under it goes from page to page, as the
numbers under a web search's results do; each page gets its own thumbnail
loader. The status bar says which image is on screen, counted in all of them
(image 602 of 1,298), as you scroll and from page to page.

Results belong to the search that found them. When the Search Parameters
tab asks for anything else (setForm), they are cleared, summary and all, and
the tab says why, with Search Again to search as the form is set now. Only
asking for part of the same folders keeps them (services/keptResultsService.
py): removing a search folder takes its images off (keepFolders), unless a
folder still listed holds them too. When none is left, or the list is
emptied, the results are cleared all the same.

A Duplicates search lists its images group by group: each name says which
group and which copy it is (Group 5 of 120, copy 2 of 3), every other group
is shaded, and the status bar counts by group. Taking images off keeps the
groups whole: an image left with no copy in the search folders goes too.

A Like an Image search lists the most alike first, and each name says how
alike (98 % alike). After a search by what images show - Duplicates, Like an
Image or Describe It - each name is followed by the file's size, as File
Explorer gives it (2,457 KB), which helps tell copies apart. A search that could
not run - its picture unreadable, say - is a failure, so its reason goes to a
dialog.

What can be done with an image - opening, renaming, rotating or deleting it - is
imageActions.py. It says here what became of the file, and the results follow:
the new name, the picture and size as they are now, or one image fewer, by the
same rules as when a folder is removed.
"""

from __future__ import annotations

import copy
import html
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QShowEvent
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import keptResultsService, searchParametersService
from imageSearchWorkbench.services.duplicates import groupLabels
from imageSearchWorkbench.services.keptResultsService import TakenOff
from imageSearchWorkbench.services.resultPagesService import (
    clampPage,
    describePage,
    describeView,
    pageCount,
    pageSlice,
)
from imageSearchWorkbench.services.searchOutcomeText import (
    alikeCaption,
    deletedStatus,
    noneLeftAfterDeleting,
    noneLeftStatus,
    outcomeStatus,
    sizeText,
    takenOffStatus,
)
from imageSearchWorkbench.services.searchWorkers import (
    SearchWorker,
    StoppableWorker,
    ThumbnailLoader,
)
from imageSearchWorkbench.services.statusText import joinStatus
from imageSearchWorkbench.ui.searchResults import resultsSummary
from imageSearchWorkbench.ui.searchResults.imageActions import ImageActions
from imageSearchWorkbench.ui.searchResults.resultsSummary import foldersClearedText, noSearchYet
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip
from imageSearchWorkbench.ui.widgets.pageBar import PageBar
from imageSearchWorkbench.ui.widgets.reportingView import ReportingView


class SearchResultsView(ReportingView):
    tabTitle = "Search Results"
    # An image the user wants the copies of, from the strip's right-click menu.
    findCopiesRequested = Signal(Path)
    # An image's file was moved to the Recycle Bin, or rotated, from here.
    imageDeleted = Signal(Path)
    imageRotated = Signal()
    # Search Again, in place of results cleared as the search parameters changed.
    searchAgainRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.searchWorker: SearchWorker | None = None
        self.thumbnailLoader: ThumbnailLoader | None = None
        # Stopped workers are kept referenced until their threads have ended.
        self.retiredWorkers: list[StoppableWorker] = []
        self.criteriaLines: list[str] = []  # what the search shown asked for
        self.found: list[Path] = []  # every image the search listed, in order
        self.groupOf: list[int] = []  # Duplicates: the group of each image found
        self.alike: list[int] = []  # Like an Image: how alike each image found is, in %
        self.sizes: dict[Path, int] = {}  # by what images show: each file's size, in bytes
        self.page = 1
        self.outcome: SearchOutcome | None = None  # what the search reported
        self.asked: SearchParameters | None = None  # the search shown, as it was asked for
        self.folders: list[Path] = []  # the search folders now; may have lost some since
        self.takenOff = TakenOff()  # images taken off the results since the search
        self.emptyStatus = ""  # with the results cleared: why, for the bar on coming back

        self.summaryLabel = QLabel(noSearchYet)
        self.summaryLabel.setObjectName("summaryLabel")
        self.summaryLabel.setWordWrap(True)
        self.summaryLabel.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        links = Qt.TextInteractionFlag
        self.summaryLabel.setTextInteractionFlags(links.LinksAccessibleByMouse
                                                  | links.LinksAccessibleByKeyboard)
        self.summaryLabel.linkActivated.connect(self.onSummaryLink)
        orientation = (Qt.Orientation.Horizontal
                       if appConfig.filmStripOrientation == "horizontal"
                       else Qt.Orientation.Vertical)
        self.filmStrip = FilmStrip(
            appConfig.filmStripMinThumbnail, appConfig.thumbnailLoadSize, orientation,
            appConfig.thumbnailMemoryMegabytes * 1024 * 1024 // 4,
        )
        self.filmStrip.setObjectName("filmStrip")
        self.filmStrip.thumbnailsWanted.connect(self.onThumbnailsWanted)
        self.filmStrip.viewChanged.connect(self.onViewChanged)
        # Listed by group, a Duplicates search shows each image's copies already.
        self.imageActions = ImageActions(self.filmStrip, lambda: bool(self.groupOf), self)
        self.imageActions.findCopiesRequested.connect(self.findCopiesRequested)
        self.imageActions.renamed.connect(self.onRenamed)
        self.imageActions.rotated.connect(self.onRotated)
        self.imageActions.deleted.connect(self.onDeleted)
        self.imageActions.statusMessage.connect(self.reportStatus)
        self.imageActions.errorMessage.connect(self.reportError)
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
        self.groupOf = []
        self.alike = []
        self.sizes = {}
        self.outcome = None
        self.asked = copy.deepcopy(parameters)  # whatever happens to the form later
        self.folders = list(parameters.folder.folders)
        self.takenOff = TakenOff()
        self.emptyStatus = ""
        self.showPage(1)
        self.setSummary("<i>Searching...</i>")
        self.reportStatus("Searching...")
        worker = SearchWorker(parameters, parent=self)
        worker.searchFinished.connect(self.onSearchFinished)
        worker.searchProgress.connect(self.onSearchProgress)
        worker.finished.connect(self.onWorkerFinished)
        self.searchWorker = worker
        worker.start()

    def onSearchFinished(self, outcome: SearchOutcome) -> None:
        if self.sender() is not self.searchWorker or outcome.stopped:
            return  # an older search, superseded by a newer one
        self.searchWorker = None
        self.outcome = outcome
        self.found = list(outcome.images)
        self.groupOf = list(outcome.groupOf)
        self.alike = list(outcome.alike)
        self.sizes = dict(outcome.fileSizes)
        if outcome.failure:
            self.reportError("Start Search", outcome.failure)
        if self.asked is not None and self.folders != self.asked.folder.folders:
            # Folders were removed while it searched: their images never show.
            self.takenOff = TakenOff(*self.keepCovered())
            if not self.found:
                self.emptyResults(resultsSummary.noneLeftHtml(len(outcome.images)),
                                  noneLeftStatus(len(outcome.images)))
                return
        self.setSummary(self.outcomeHtml(outcome))
        self.reportStatus(outcomeStatus(outcome))
        self.showPage(1)

    def onSearchProgress(self, news: str) -> None:
        if self.sender() is self.searchWorker:
            self.setSummary(f"<i>Searching... {html.escape(news)}</i>")
            self.reportStatus(news)

    # ------------------------------------------------------------- pages --

    def pageCount(self) -> int:
        return pageCount(len(self.found), appConfig.imagesPerPage)

    def showPage(self, page: int) -> None:
        """Show page `page` of the images found in the strip, with its buttons under it."""
        perPage = appConfig.imagesPerPage
        count = self.pageCount()
        self.page = clampPage(page, count) if count else 1
        rows = pageSlice(self.page, perPage)
        images = self.found[rows] if count else []
        self.stopThumbnails()  # its rows were the last page's
        captions = shaded = details = None
        if self.groupOf and images:
            onPage = range(rows.start, rows.start + len(images))
            captions = groupLabels.captionsFor(self.groupOf, onPage)
            shaded = groupLabels.shadedRows(self.groupOf[rows])
        elif self.alike and images:
            captions = [alikeCaption(percent) for percent in self.alike[rows]]
        if self.sizes:
            details = [sizeText(self.sizes[image]) if image in self.sizes else ""
                       for image in images]
        self.filmStrip.setImages(images, captions, shaded, details)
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
            self.reportStatus(self.viewText(first, last))

    def viewText(self, first: int, last: int) -> str:
        start = pageSlice(self.page, appConfig.imagesPerPage).start
        if self.groupOf:
            return groupLabels.describeGroupView(self.groupOf, start + first, start + last)
        return describeView(start + first, start + last, len(self.found))

    def showEvent(self, event: QShowEvent) -> None:
        """Coming back to the tab: the bar may hold another tab's news; say what is in view,
        or, with the results cleared, why."""
        super().showEvent(event)
        viewed = self.filmStrip.rowsInView() if self.filmStrip.isVisible() else None
        said = self.viewText(*viewed) if viewed is not None and self.found else self.emptyStatus
        if said:
            self.reportStatus(said)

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
        if self.criteriaLines:
            self.emptyResults(foldersClearedText,
                              "Search folders cleared, and the search results with them.")

    def emptyResults(self, summary: str, status: str, report: bool = True) -> None:
        """Take the search shown off the tab, stopping it if it runs; `summary` says why,
        and `status` too: now if `report`, and on coming back to the tab."""
        self.stopWorkers()
        self.criteriaLines = []
        self.found = []
        self.groupOf = []
        self.alike = []
        self.sizes = {}
        self.outcome = self.asked = None
        self.folders = []
        self.takenOff = TakenOff()
        self.showPage(1)  # an empty strip, hidden, and no page buttons
        self.summaryLabel.setText(summary)
        self.emptyStatus = status
        if report:
            self.reportStatus(status)

    def keepFolders(self, folders: list[Path]) -> None:
        """The search folders changed: take off the images no folder still listed holds.

        An image stays while a folder left in the list - searched as these
        results were, with or without its subfolders - would find it. With no
        folders left, or no image, the results are cleared. During a search,
        this waits for it to finish.
        """
        if not folders:
            self.clearResults()
            return
        if self.asked is None:
            return  # nothing searched, nothing to take off
        self.folders = list(folders)
        if self.searchWorker is None:
            self.takeOffUncovered()

    def takeOffUncovered(self) -> None:
        before = list(self.found)
        dropped, alone = self.keepCovered()
        if not self.found and self.folders != self.asked.folder.folders:
            # Nothing left to show: its summary would describe images that are gone.
            self.emptyResults(resultsSummary.noneLeftHtml(len(before)),
                              noneLeftStatus(len(before)))
            return
        if not dropped:
            return
        viewed = self.filmStrip.viewed[0] if self.filmStrip.viewed else 0
        start = pageSlice(self.page, appConfig.imagesPerPage).start + viewed
        anchor = keptResultsService.nearestKept(before, self.found, start)
        self.takenOff.withFolders += dropped
        self.takenOff.aloneAfterFolders += alone
        if self.outcome is not None:
            self.setSummary(self.outcomeHtml(self.outcome))
        self.reportStatus(takenOffStatus(dropped, alone, len(self.found)))
        self.showImage(anchor)

    def keepCovered(self) -> tuple[int, int]:
        """Keep the images a search folder still holds: (how many went with folders,
        how many more went for having no copy left, for Duplicates)."""
        kept = keptResultsService.keepCovered(self.found, self.groupOf, self.alike, self.folders,
                                              self.asked.folder.includeSubfolders)
        self.found, self.groupOf, self.alike = kept.found, kept.groupOf, kept.alike
        return kept.dropped, kept.alone

    def showImage(self, index: int) -> None:
        """Show the page holding image `index` of all found, scrolled to it."""
        perPage = appConfig.imagesPerPage
        self.showPage(index // perPage + 1)
        self.layout().activate()  # the summary may have grown a line: the strip's size is final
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
        self.imageActions.shutDown(waitMilliseconds)
        self.filmStrip.shutDown(waitMilliseconds)
        for worker in list(self.retiredWorkers):
            worker.wait(waitMilliseconds)

    # ----------------------------------------------------------- summary --

    def setSummary(self, footer: str) -> None:
        self.summaryLabel.setText(resultsSummary.summaryHtml(self.criteriaLines, footer))

    def setForm(self, parameters: SearchParameters) -> str:
        """The form as the Search Parameters tab has it now. Results it no longer asks for
        are cleared, a search still running stopped: returns the news for the bar, or ""."""
        if self.asked is None or keptResultsService.stillAnswers(self.asked, parameters):
            return ""
        self.emptyResults(resultsSummary.changedHtml, resultsSummary.changedStatus,
                          report=False)  # the window adds it to what the form says
        return resultsSummary.clearedNews

    def onSummaryLink(self, link: str) -> None:
        if link == resultsSummary.searchAgainLink:
            self.searchAgainRequested.emit()

    def outcomeHtml(self, outcome: SearchOutcome) -> str:
        return resultsSummary.outcomeHtml(outcome, len(self.found), bool(self.groupOf),
                                          self.takenOff)

    # ------------------------------------------------------ changed files --

    def placeOf(self, image: Path) -> tuple[int, int]:
        """Where `image` is in all found, and its row in the strip; -1 where it is not."""
        if image not in self.found:
            return -1, -1  # these results are not the ones it was in, or it was taken off
        index = self.found.index(image)
        row = index - pageSlice(self.page, appConfig.imagesPerPage).start
        return index, row if self.filmStrip.imagePath(row) == image else -1

    def onRenamed(self, old: Path, new: Path) -> None:
        """Keep the new name everywhere the old one is held: a page shown again shows it."""
        index, row = self.placeOf(old)
        if index >= 0:
            self.found[index] = new
        if old in self.sizes:  # the same file, under its new name
            self.sizes[new] = self.sizes.pop(old)
        if row >= 0:
            self.filmStrip.setImagePath(row, new)
            if self.thumbnailLoader is not None:  # its picture may be read again later
                self.thumbnailLoader.replaceImage(row, new)
        if new != old:
            self.reportStatus(f"Renamed {old.name} to {new.name}.")

    def onRotated(self, image: Path, size: int) -> None:
        """Show the image as its file is now, and the file's size if sizes are shown."""
        if image in self.sizes:
            self.sizes[image] = size
        _index, row = self.placeOf(image)
        self.filmStrip.refreshImage(row, sizeText(size) if image in self.sizes else "")
        self.imageRotated.emit()

    def onDeleted(self, image: Path) -> None:
        """Take the image off the results: the one after it is shown in its place, if any."""
        self.imageDeleted.emit(image)
        index, _row = self.placeOf(image)
        if index < 0:
            self.reportStatus(deletedStatus(image.name))
            return
        before, inGroups = self.found, bool(self.groupOf)
        kept = keptResultsService.keepAllBut(image, self.found, self.groupOf, self.alike)
        self.found, self.groupOf, self.alike = kept.found, kept.groupOf, kept.alike
        if not self.found:
            self.emptyResults(resultsSummary.allDeletedHtml(inGroups), joinStatus(
                deletedStatus(image.name), noneLeftAfterDeleting(inGroups)))
            return
        self.takenOff.deleted += 1
        self.takenOff.aloneAfterDeleting += kept.alone
        alone = set(before) - set(self.found) - {image} if kept.alone else set()
        self.setSummary(self.outcomeHtml(self.outcome))
        self.showImage(keptResultsService.nearestKept(before, self.found, index))
        viewed = self.filmStrip.rowsInView() if self.isVisible() else None
        self.reportStatus(joinStatus(deletedStatus(image.name, *(each.name for each in alone)),
                                     self.viewText(*viewed) if viewed else ""))
