"""Tests for the Search Results tab."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from searchFixtures import likeSearch, makeImages, makePicture, saveCopy, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.services.searchOutcomeText import outcomeStatus
from imageSearchWorkbench.services.searchWorkers import SearchWorker
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView
from imageSearchWorkbench.ui.widgets.filmStrip import captionRole, shadedRole


@pytest.fixture
def views():
    """Every view a test makes, shut down afterwards as the window does on close.

    The thumbnail loader waits for work until stopped; a running thread that
    is destroyed takes the process down with it.
    """
    made: list[SearchResultsView] = []
    yield made
    for view in made:
        view.shutDown(5000)


def makeView(qtbot, views) -> SearchResultsView:
    view = SearchResultsView()
    qtbot.addWidget(view)
    views.append(view)
    view.resize(900, 600)
    view.show()
    return view


def waitForSearch(qtbot, view: SearchResultsView) -> None:
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)


def pictureShown(view: SearchResultsView, row: int) -> bool:
    return view.filmStrip.item(row).icon().cacheKey() != view.filmStrip.placeholder.cacheKey()


def testTheStripIsHiddenUntilImagesAreFound(qtbot, views) -> None:
    view = makeView(qtbot, views)
    assert not view.filmStrip.isVisible()
    assert "No search has been run yet" in view.summaryLabel.text()


def testFoundImagesFillTheStripWithTheirThumbnails(qtbot, views, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png", "c.png")
    view = makeView(qtbot, views)

    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert view.filmStrip.isVisible()
    assert view.filmStrip.images() == images
    assert "Found 3 images." in view.summaryLabel.text()
    assert "Double-click" in view.summaryLabel.text()
    qtbot.waitUntil(lambda: pictureShown(view, 0), timeout=5000)  # read on demand


def testNothingFoundSaysSoAndHidesTheStrip(qtbot, views, tmp_path) -> None:
    view = makeView(qtbot, views)
    with qtbot.waitSignal(view.statusMessage, timeout=5000,
                          check_params_cb=lambda message: message != "Searching..."):
        view.showSearch(withFolder(tmp_path))
    assert not view.filmStrip.isVisible()
    assert "No images matched" in view.summaryLabel.text()


def testCriteriaNotAppliedYetAreSaid(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path, "a.png")
    parameters = withFolder(tmp_path)
    parameters.filters.cameraMake = "Canon"
    view = makeView(qtbot, views)

    view.showSearch(parameters)
    waitForSearch(qtbot, view)

    assert "Not applied yet" in view.summaryLabel.text()
    assert "Camera Make" in view.summaryLabel.text()


def testANewSearchReplacesTheOldOne(qtbot, views, tmp_path) -> None:
    first = makeImages(tmp_path / "first", "a.png", "b.png")
    second = makeImages(tmp_path / "second", "c.png")
    view = makeView(qtbot, views)

    view.showSearch(withFolder(first[0].parent))
    view.showSearch(withFolder(second[0].parent))
    waitForSearch(qtbot, view)
    qtbot.wait(50)  # anything late from the first search would land now

    assert view.filmStrip.images() == second


def testDoubleClickOpensTheImageInTheDefaultViewer(qtbot, views, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    opened: list[str] = []
    monkeypatch.setattr(
        "imageSearchWorkbench.services.fileOpenService.QDesktopServices.openUrl",
        lambda url: opened.append(url.toLocalFile()) or True,
    )
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    strip = view.filmStrip
    qtbot.waitUntil(lambda: strip.visualItemRect(strip.item(0)).isValid(), timeout=2000)
    where = strip.visualItemRect(strip.item(0)).center()
    # As a real mouse sends it: the first click, then the double-click.
    qtbot.mouseClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=where)
    qtbot.mouseDClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=where)

    assert [Path(path) for path in opened] == [image]


def testAnImageGoneSinceTheSearchIsAFailureWithAReason(qtbot, views, tmp_path) -> None:
    view = makeView(qtbot, views)
    with qtbot.waitSignal(view.errorMessage) as failure:
        view.imageActions.openImage(tmp_path / "deleted.jpg")
    assert failure.args[0] == "Open Image"
    assert "no longer there" in failure.args[1]


def testNoViewerIsAFailureWithAReason(qtbot, views, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    monkeypatch.setattr(
        "imageSearchWorkbench.services.fileOpenService.QDesktopServices.openUrl",
        lambda url: False,
    )
    view = makeView(qtbot, views)
    with qtbot.waitSignal(view.errorMessage) as failure:
        view.imageActions.openImage(image)
    assert "Default apps" in failure.args[1]


def testShuttingDownEndsTheThreads(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))

    view.shutDown(5000)

    assert not view.isSearching()
    assert all(worker.isFinished() for worker in view.retiredWorkers)


def testTheSummaryIsAboveAVerticalStripThatTakesTheFullWidth(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path, "a.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    summary, strip = view.summaryLabel.geometry(), view.filmStrip.geometry()
    assert summary.bottom() < strip.top()
    margins = view.layout().contentsMargins()
    assert strip.width() == view.width() - margins.left() - margins.right()


def testTheSummaryIsLeftOfAHorizontalStrip(qtbot, views, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(appConfig, "filmStripOrientation", "horizontal")
    makeImages(tmp_path, "a.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert not view.filmStrip.isVertical()
    assert view.summaryLabel.geometry().right() < view.filmStrip.geometry().left()


# ------------------------------------------------------------ renaming --


def searchedFolder(qtbot, views, tmp_path) -> SearchResultsView:
    makeImages(tmp_path, "IMG_1.png", "IMG_2.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)
    return view


def testRenamingAnImageRenamesItsFileAndShowsTheNewName(qtbot, views, tmp_path) -> None:
    view = searchedFolder(qtbot, views, tmp_path)

    with qtbot.waitSignal(view.statusMessage, check_params_cb=lambda m: m.startswith("Renamed")):
        view.imageActions.renameImage(0, "Sunset")

    assert (tmp_path / "Sunset.png").exists() and not (tmp_path / "IMG_1.png").exists()
    assert view.filmStrip.item(0).text() == "Sunset.png"
    assert view.filmStrip.imagePath(0) == tmp_path / "Sunset.png"


def testARenameThatFailsIsAFailureWithAReason(qtbot, views, tmp_path) -> None:
    view = searchedFolder(qtbot, views, tmp_path)
    (tmp_path / "Sunset.png").write_bytes(b"made meanwhile")

    with qtbot.waitSignal(view.errorMessage) as failure:
        view.imageActions.renameImage(0, "Sunset")

    title, message = failure.args
    assert title == "Rename Image"
    assert "IMG_1.png could not be renamed to Sunset.png" in message
    assert "already exists" in message and "Choose another name." in message
    assert view.filmStrip.item(0).text() == "IMG_1.png"
    assert (tmp_path / "Sunset.png").read_bytes() == b"made meanwhile"


def testANameGivenUpOnIsOnlyNoted(qtbot, views) -> None:
    view = makeView(qtbot, views)
    with qtbot.waitSignal(view.statusMessage) as status:
        view.filmStrip.renameAbandoned.emit("Beach.jpg already exists in this folder.")
    assert status.args == ["Not renamed: Beach.jpg already exists in this folder."]


# ------------------------------------------------------------- pages --


@pytest.fixture
def pagesOfThree(monkeypatch):
    monkeypatch.setattr(appConfig, "imagesPerPage", 3)


def pagedSearch(qtbot, views, tmp_path) -> tuple[SearchResultsView, list[Path]]:
    images = makeImages(tmp_path, *(f"{letter}.png" for letter in "abcdefg"))
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)
    return view, images


def choosePage(qtbot, view: SearchResultsView, page: int) -> None:
    qtbot.mouseClick(view.pageBar.pageButton(page), Qt.MouseButton.LeftButton)


def testMoreThanAPageIsShownAPageAtATime(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, images = pagedSearch(qtbot, views, tmp_path)

    assert view.filmStrip.images() == images[:3]
    assert view.pageBar.isVisible()
    assert view.pageBar.pageButton(1).isChecked() and view.pageBar.pageButton(3) is not None
    assert view.pageBar.rangeLabel.text() == "Images 1\u20133 of 7"
    assert "Found 7 images. Shown in pages of 3." in view.summaryLabel.text()


def testAPageButtonShowsThatPageWithItsPictures(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, images = pagedSearch(qtbot, views, tmp_path)

    with qtbot.waitSignal(view.statusMessage) as status:
        choosePage(qtbot, view, 3)

    assert view.filmStrip.images() == images[6:]
    assert status.args == ["Currently viewing image 7 of 7"]  # counted in all, not the page
    assert not view.pageBar.nextButton.isEnabled()
    qtbot.waitUntil(lambda: pictureShown(view, 0), timeout=5000)  # read for this page


def testNextAndPreviousStepThroughThePages(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, images = pagedSearch(qtbot, views, tmp_path)

    qtbot.mouseClick(view.pageBar.nextButton, Qt.MouseButton.LeftButton)
    assert view.filmStrip.images() == images[3:6]
    qtbot.mouseClick(view.pageBar.previousButton, Qt.MouseButton.LeftButton)
    assert view.filmStrip.images() == images[:3]


def testOnePageOfResultsHasNoPageButtons(qtbot, views, tmp_path, pagesOfThree) -> None:
    makeImages(tmp_path, "a.png", "b.png", "c.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert view.filmStrip.isVisible() and not view.pageBar.isVisible()
    assert "pages" not in view.summaryLabel.text()


def testANewSearchStartsAtTheFirstPage(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, images = pagedSearch(qtbot, views, tmp_path)
    choosePage(qtbot, view, 2)

    view.showSearch(withFolder(tmp_path))
    assert not view.pageBar.isVisible()  # nothing to page through while searching
    waitForSearch(qtbot, view)

    assert view.page == 1 and view.filmStrip.images() == images[:3]


def testARenameOnALaterPageIsKeptWhenThePageIsShownAgain(
        qtbot, views, tmp_path, pagesOfThree) -> None:
    view, images = pagedSearch(qtbot, views, tmp_path)
    choosePage(qtbot, view, 2)

    with qtbot.waitSignal(view.statusMessage, check_params_cb=lambda m: m.startswith("Renamed")):
        view.imageActions.renameImage(1, "Sunset")  # e.png, the second on page 2

    assert view.found[4] == tmp_path / "Sunset.png"
    assert view.thumbnailLoader.images[1] == tmp_path / "Sunset.png"  # read from there now
    choosePage(qtbot, view, 1)
    choosePage(qtbot, view, 2)
    assert view.filmStrip.item(1).text() == "Sunset.png"


def testMoreThanCanBeListedSaysHowManyAreListed() -> None:
    outcome = SearchOutcome(images=[Path(f"{n}.jpg") for n in range(1200)], matchedCount=150_000)
    assert outcomeStatus(outcome) == (
        "Found 150,000 images. Only the first 1,200 are listed, in pages of 500.")


def testThePageButtonsStayPutFromPageToPage(qtbot, views, tmp_path, monkeypatch) -> None:
    """The range text changes width (Images 1-3, Images 1,000-1,002); the buttons must not move."""
    monkeypatch.setattr(appConfig, "imagesPerPage", 1)
    makeImages(tmp_path, *(f"{number:02d}.png" for number in range(12)))
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)
    bar = view.pageBar

    def firstButtonX() -> int:
        qtbot.wait(50)  # let the layout settle
        return bar.pageButton(1).mapTo(bar, bar.pageButton(1).rect().topLeft()).x()

    onFirst = firstButtonX()
    choosePage(qtbot, view, 12)
    assert firstButtonX() == onFirst



# -------------------------------------------------------- in view --


def scrollToRow(view: SearchResultsView, row: int) -> None:
    strip = view.filmStrip
    strip.alongScrollBar().setValue(row * strip.cellStep())


def testAfterASearchTheBarSaysWhichImageIsInView(qtbot, views, tmp_path, pagesOfThree) -> None:
    makeImages(tmp_path, *(f"{letter}.png" for letter in "abcdefg"))
    view = makeView(qtbot, views)
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert said[-1] == "Currently viewing image 1 of 7"  # not the summary over again


def testScrollingSaysTheNumberOfTheImageInViewAmongAllFound(
        qtbot, views, tmp_path, pagesOfThree) -> None:
    view, _images = pagedSearch(qtbot, views, tmp_path)
    choosePage(qtbot, view, 2)

    with qtbot.waitSignal(view.statusMessage) as status:
        scrollToRow(view, 2)

    assert status.args == ["Currently viewing image 6 of 7"]  # third on page 2


def testScrollingWithinOneImageSaysNothingNew(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, _images = pagedSearch(qtbot, views, tmp_path)
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.filmStrip.alongScrollBar().setValue(view.filmStrip.cellStep() // 4)  # still mostly a.png

    assert said == []


def testComingBackToTheTabSaysWhichImageIsInView(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, _images = pagedSearch(qtbot, views, tmp_path)
    choosePage(qtbot, view, 3)
    view.hide()
    view.reportStatus("Something said on another tab")

    with qtbot.waitSignal(view.statusMessage) as status:
        view.show()

    assert status.args == ["Currently viewing image 7 of 7"]


# ------------------------------------------------- folders cleared --


def testClearedFoldersClearTheResults(qtbot, views, tmp_path, pagesOfThree) -> None:
    view, _images = pagedSearch(qtbot, views, tmp_path)

    with qtbot.waitSignal(view.statusMessage) as status:
        view.clearResults()

    assert view.found == [] and view.filmStrip.count() == 0
    assert not view.filmStrip.isVisible() and not view.pageBar.isVisible()
    assert "search folders were cleared" in view.summaryLabel.text()
    assert "Found" not in view.summaryLabel.text()
    assert status.args == ["Search folders cleared, and the search results with them."]


def testClearedFoldersStopASearchStillRunning(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))

    view.clearResults()

    assert not view.isSearching()
    qtbot.wait(300)  # the stopped search may still report: it must not be shown
    assert view.filmStrip.count() == 0 and not view.filmStrip.isVisible()
    assert "search folders were cleared" in view.summaryLabel.text()


def testWithNoSearchShownThereIsNothingToClear(qtbot, views) -> None:
    view = makeView(qtbot, views)
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.clearResults()

    assert "No search has been run yet" in view.summaryLabel.text() and said == []


def testANewSearchAfterClearingShowsItsResults(qtbot, views, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)
    view.clearResults()

    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert view.filmStrip.images() == images and "Found 2 images." in view.summaryLabel.text()


# ------------------------------------------------- folders removed --


def searchOf(qtbot, views, *folders: Path, includeSubfolders: bool = True) -> SearchResultsView:
    parameters = withFolder(folders[0])
    parameters.folder.folders = list(folders)
    parameters.folder.includeSubfolders = includeSubfolders
    view = makeView(qtbot, views)
    view.showSearch(parameters)
    waitForSearch(qtbot, view)
    return view


def testRemovingAFolderTakesItsImagesOff(qtbot, views, tmp_path) -> None:
    kept = makeImages(tmp_path / "A", "a1.png", "a2.png")
    makeImages(tmp_path / "B", "b1.png")
    view = searchOf(qtbot, views, tmp_path / "A", tmp_path / "B")

    with qtbot.waitSignal(view.statusMessage) as status:
        view.keepFolders([tmp_path / "A"])

    assert view.found == kept and view.filmStrip.images() == kept
    assert status.args == ["1 image from removed folders taken off the search results; 2 left."]
    summary = view.summaryLabel.text()
    assert "Found 3 images." in summary  # what the search found
    assert "1 was taken off with folders removed from the search folders; 2 left." in summary


def testAnImageAFolderLeftStillHoldsStays(qtbot, views, tmp_path) -> None:
    images = makeImages(tmp_path / "A", "a.png") + makeImages(tmp_path / "A" / "sub", "s.png")
    view = searchOf(qtbot, views, tmp_path / "A", tmp_path / "A" / "sub")
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.keepFolders([tmp_path / "A"])  # A takes in sub, with subfolders searched

    assert view.found == images and said == []


def testWithoutSubfoldersAParentDoesNotHoldThem(qtbot, views, tmp_path) -> None:
    top = makeImages(tmp_path / "A", "a.png")
    makeImages(tmp_path / "A" / "sub", "s.png")
    view = searchOf(qtbot, views, tmp_path / "A", tmp_path / "A" / "sub",
                    includeSubfolders=False)

    view.keepFolders([tmp_path / "A"])

    assert view.found == top


def testAddingAFolderTakesNothingOff(qtbot, views, tmp_path) -> None:
    images = makeImages(tmp_path / "A", "a.png")
    view = searchOf(qtbot, views, tmp_path / "A")
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.keepFolders([tmp_path / "A", tmp_path / "B"])

    assert view.found == images and said == []


def nineInThreeFolders(tmp_path) -> list[Path]:
    return [image for name in "XYZ"
            for image in makeImages(tmp_path / name, *(f"{name}{n}.png" for n in (1, 2, 3)))]


def testTheImageInViewStaysInView(qtbot, views, tmp_path, pagesOfThree) -> None:
    images = nineInThreeFolders(tmp_path)
    view = searchOf(qtbot, views, *(tmp_path / name for name in "XYZ"))
    choosePage(qtbot, view, 3)  # Z1, Z2, Z3
    view.filmStrip.alongScrollBar().setValue(view.filmStrip.cellStep())  # Z2 in view

    view.keepFolders([tmp_path / "X", tmp_path / "Z"])

    assert view.page == 2 and view.filmStrip.images() == images[6:]  # Z's are page 2 now
    assert view.filmStrip.viewed == (1, 1)  # still Z2


def testAnImageTakenOffGivesWayToTheNextOne(qtbot, views, tmp_path, pagesOfThree) -> None:
    images = nineInThreeFolders(tmp_path)
    view = searchOf(qtbot, views, *(tmp_path / name for name in "XYZ"))
    choosePage(qtbot, view, 2)  # Y1, Y2, Y3: all to go

    view.keepFolders([tmp_path / "X", tmp_path / "Z"])

    assert view.filmStrip.images() == images[6:] and view.filmStrip.viewed == (0, 0)  # Z1


def testFoldersRemovedDuringASearchAreTakenOffWhenItFinishes(qtbot, views, tmp_path) -> None:
    kept = makeImages(tmp_path / "A", "a.png")
    makeImages(tmp_path / "B", "b.png")
    parameters = withFolder(tmp_path / "A")
    parameters.folder.folders.append(tmp_path / "B")
    view = makeView(qtbot, views)

    view.showSearch(parameters)
    view.keepFolders([tmp_path / "A"])
    waitForSearch(qtbot, view)

    assert view.found == kept
    assert "1 was taken off" in view.summaryLabel.text()


def testARenameFindsItsImageAfterOthersWereTakenOff(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path / "A", "a.png")
    b1, _b2 = makeImages(tmp_path / "B", "b1.png", "b2.png")
    view = searchOf(qtbot, views, tmp_path / "A", tmp_path / "B")
    view.keepFolders([tmp_path / "B"])  # b1 moves from 1 to 0

    view.onRenamed(b1, tmp_path / "B" / "Sunset.png")  # asked for at its old place

    assert view.found[0] == tmp_path / "B" / "Sunset.png"



def testPagesAreNotMentionedOnceTooFewAreLeftForThem(qtbot, views, tmp_path, pagesOfThree) -> None:
    nineInThreeFolders(tmp_path)
    view = searchOf(qtbot, views, *(tmp_path / name for name in "XYZ"))
    assert "Shown in pages of 3." in view.summaryLabel.text()

    view.keepFolders([tmp_path / "Z"])

    assert "Found 9 images.</b>" in view.summaryLabel.text()
    assert not view.pageBar.isVisible()



def testTheImageInViewIsLinedUpWhenItsTabComesBack(qtbot, views, tmp_path, pagesOfThree) -> None:
    """Folders are removed on the other tab, with this one hidden."""
    images = nineInThreeFolders(tmp_path)
    view = searchOf(qtbot, views, *(tmp_path / name for name in "XYZ"))
    choosePage(qtbot, view, 3)
    strip = view.filmStrip
    strip.alongScrollBar().setValue(strip.cellStep())  # Z2 at the top
    view.hide()

    view.keepFolders([tmp_path / "X", tmp_path / "Z"])
    view.show()
    qtbot.waitExposed(view)

    assert strip.images() == images[6:]
    assert strip.alongScrollBar().value() == strip.cellStep()  # Z2 at the top, exactly
    assert strip.viewed == (1, 1)


def testASecondRemovalWhileHiddenStartsFromTheImageStillToBeShown(
        qtbot, views, tmp_path, pagesOfThree) -> None:
    images = nineInThreeFolders(tmp_path)
    view = searchOf(qtbot, views, *(tmp_path / name for name in "XYZ"))
    choosePage(qtbot, view, 3)
    view.filmStrip.alongScrollBar().setValue(view.filmStrip.cellStep() * 2)  # Z3
    view.hide()

    view.keepFolders([tmp_path / "X", tmp_path / "Z"])  # Z3: page 2, row 2
    view.keepFolders([tmp_path / "Z"])  # Z3: page 1, row 2
    view.show()
    qtbot.waitExposed(view)

    assert view.filmStrip.images() == images[6:] and view.filmStrip.viewed == (2, 2)



def picturePairs(one: Path, two: Path) -> dict[str, Path]:
    """a in one with its copy in two; c in one with its copy beside it; b alone."""
    a = makePicture(one / "a.jpg", seed=1)
    c = makePicture(one / "c.jpg", seed=3)
    return {"a": a, "a copy": saveCopy(a, two / "a copy.jpg", scale=0.5),
            "b": makePicture(one / "b.jpg", seed=2),
            "c": c, "c copy": saveCopy(c, one / "c copy.jpg", scale=0.7)}


def duplicatesSearch(*folders: Path):
    parameters = withFolder(folders[0])
    parameters.folder.folders = list(folders)
    parameters.kind = SearchKind.duplicates
    return parameters


def testDuplicatesAreShownGroupByGroup(qtbot, views, tmp_path) -> None:
    pictures = picturePairs(tmp_path / "one", tmp_path / "two")
    view = makeView(qtbot, views)
    said: list[str] = []
    view.statusMessage.connect(said.append)

    view.showSearch(duplicatesSearch(tmp_path / "one", tmp_path / "two"))
    waitForSearch(qtbot, view)

    strip = view.filmStrip
    # "c copy" sorts before "c" (a space before a dot), so it leads its group.
    assert strip.images() == [pictures["a"], pictures["a copy"],
                              pictures["c copy"], pictures["c"]]
    captions = [strip.item(row).data(captionRole) for row in range(strip.count())]
    assert captions == ["Group 1 of 2, copy 1 of 2", "Group 1 of 2, copy 2 of 2",
                        "Group 2 of 2, copy 1 of 2", "Group 2 of 2, copy 2 of 2"]
    assert [bool(strip.item(row).data(shadedRole)) for row in range(4)] == [
        False, False, True, True]
    assert strip.item(1).text() == "a copy.jpg"  # the caption is not part of the name
    summary = view.summaryLabel.text()
    assert "Found 2 groups of duplicates, 4 images in all." in summary
    assert "Not applied yet" not in summary
    qtbot.waitUntil(lambda: any("group 1 of 2, copy 1 of 2" in line for line in said))


def testRemovingAFolderTakesOffCopiesLeftWithNoCopy(qtbot, views, tmp_path) -> None:
    pictures = picturePairs(tmp_path / "one", tmp_path / "two")
    view = makeView(qtbot, views)
    view.showSearch(duplicatesSearch(tmp_path / "one", tmp_path / "two"))
    waitForSearch(qtbot, view)

    view.keepFolders([tmp_path / "one"])

    assert view.found == [pictures["c copy"], pictures["c"]]
    assert view.filmStrip.item(0).data(captionRole) == "Group 1 of 1, copy 1 of 2"
    assert "with no copy left" in view.summaryLabel.text()


def testADuplicatesSearchSendsNewsWhileItReads(qtbot, tmp_path) -> None:
    picturePairs(tmp_path / "one", tmp_path / "two")
    worker = SearchWorker(duplicatesSearch(tmp_path / "one", tmp_path / "two"))
    news: list[str] = []
    worker.searchProgress.connect(news.append)
    with qtbot.waitSignal(worker.finished, timeout=10000):
        worker.start()
    qtbot.waitUntil(lambda: "Comparing 5 images..." in news, timeout=3000)
    assert "Reading images: 5 of 5" in news


def captionsOf(view: SearchResultsView) -> list[str]:
    strip = view.filmStrip
    return [strip.item(row).data(captionRole) for row in range(strip.count())]


def testLikeAnImageListsTheMostAlikeFirstSayingHowAlike(qtbot, views, tmp_path) -> None:
    pictures = picturePairs(tmp_path / "one", tmp_path / "two")
    view = makeView(qtbot, views)

    view.showSearch(likeSearch(tmp_path, pictures["a"]))  # a itself is in one
    waitForSearch(qtbot, view)

    assert view.filmStrip.images() == [pictures["a copy"]]
    assert captionsOf(view)[0].endswith(" % alike")
    assert not view.filmStrip.item(0).data(shadedRole)
    summary = view.summaryLabel.text()
    assert "Found 1 image at least 90 % like a.jpg, the most alike first." in summary
    assert "a.jpg itself is in the search folders, so it is not listed." in summary
    assert "Each name says how alike the image is to a.jpg." in summary


def testRemovingAFolderKeepsEachImageWithItsOwnLikeness(qtbot, views, tmp_path) -> None:
    pictures = picturePairs(tmp_path / "one", tmp_path / "two")
    outside = saveCopy(pictures["a"], tmp_path / "new.jpg")
    view = makeView(qtbot, views)
    view.showSearch(likeSearch(tmp_path / "one", outside))
    view.asked.folder.folders = view.folders = [tmp_path / "one", tmp_path / "two"]
    waitForSearch(qtbot, view)
    view.found, view.alike = [pictures["a copy"], pictures["a"]], [97, 100]

    view.keepFolders([tmp_path / "one"])

    assert view.found == [pictures["a"]] and view.alike == [100]
    assert captionsOf(view) == ["100 % alike"]


def testASearchThatCannotRunGoesToADialog(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path / "folder", "a.png")
    notes = tmp_path / "notes.jpg"
    notes.write_text("not a picture")
    view = makeView(qtbot, views)
    errors: list[tuple[str, str]] = []
    view.errorMessage.connect(lambda title, message: errors.append((title, message)))

    view.showSearch(likeSearch(tmp_path / "folder", notes))
    waitForSearch(qtbot, view)

    assert len(errors) == 1 and errors[0][0] == "Start Search"
    assert "could not be read as a picture" in errors[0][1]
    assert "The search could not run." in view.summaryLabel.text()


def testRightClickingAnImageOffersToFindItsCopiesAndItsLocation(qtbot, views, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    view = makeView(qtbot, views)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)
    strip = view.filmStrip

    menu = view.imageActions.menuAt(strip.visualItemRect(strip.item(1)).center())

    assert [action.text() for action in menu.actions()[:2]] == [
        "Find Copies of This Image", "Open Image Location in File Explorer"]
    with qtbot.waitSignal(view.findCopiesRequested) as asked:
        menu.actions()[0].trigger()
    assert asked.args == [tmp_path / "b.png"]
    assert view.imageActions.menuAt(QPoint(-5, -5)) is None  # not on an image: no menu
