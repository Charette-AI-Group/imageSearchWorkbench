"""Tests for the Search Results tab."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from searchFixtures import makeImages, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView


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
    parameters.similarity.enabled = True
    view = makeView(qtbot, views)

    view.showSearch(parameters)
    waitForSearch(qtbot, view)

    assert "Not applied yet" in view.summaryLabel.text()
    assert "Similar or Duplicate Images" in view.summaryLabel.text()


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
        "imageSearchWorkbench.ui.searchResults.searchResultsView.QDesktopServices.openUrl",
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
        view.openImage(tmp_path / "deleted.jpg")
    assert failure.args[0] == "Open Image"
    assert "no longer there" in failure.args[1]


def testNoViewerIsAFailureWithAReason(qtbot, views, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    monkeypatch.setattr(
        "imageSearchWorkbench.ui.searchResults.searchResultsView.QDesktopServices.openUrl",
        lambda url: False,
    )
    view = makeView(qtbot, views)
    with qtbot.waitSignal(view.errorMessage) as failure:
        view.openImage(image)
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
        view.renameImage(0, "Sunset")

    assert (tmp_path / "Sunset.png").exists() and not (tmp_path / "IMG_1.png").exists()
    assert view.filmStrip.item(0).text() == "Sunset.png"
    assert view.filmStrip.imagePath(0) == tmp_path / "Sunset.png"


def testARenameThatFailsIsAFailureWithAReason(qtbot, views, tmp_path) -> None:
    view = searchedFolder(qtbot, views, tmp_path)
    (tmp_path / "Sunset.png").write_bytes(b"made meanwhile")

    with qtbot.waitSignal(view.errorMessage) as failure:
        view.renameImage(0, "Sunset")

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
        view.renameImage(1, "Sunset")  # e.png, the second on page 2

    assert view.found[4] == tmp_path / "Sunset.png"
    assert view.thumbnailLoader.images[1] == tmp_path / "Sunset.png"  # read from there now
    choosePage(qtbot, view, 1)
    choosePage(qtbot, view, 2)
    assert view.filmStrip.item(1).text() == "Sunset.png"


def testMoreThanCanBeListedSaysHowManyAreListed() -> None:
    outcome = SearchOutcome(images=[Path(f"{n}.jpg") for n in range(1200)], matchedCount=150_000)
    assert SearchResultsView.outcomeStatus(outcome) == (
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
