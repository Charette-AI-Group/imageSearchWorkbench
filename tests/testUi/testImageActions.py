"""Tests for the Search Results strip's right-click menu, and what it does to images."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QImage
from searchFixtures import makeImages, makePicture, saveCopy, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.services import fileOpenService
from imageSearchWorkbench.services.changeFile import fileChange, recycleService
from imageSearchWorkbench.ui.mainWindow import MainWindow
from imageSearchWorkbench.ui.searchResults import imageActions
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView

location, left, right, delete = (
    imageActions.showLocationText, imageActions.rotateLeftText, imageActions.rotateRightText,
    imageActions.deleteText)


@pytest.fixture
def view(qtbot):
    made = SearchResultsView()
    qtbot.addWidget(made)
    made.resize(900, 600)
    made.show()
    yield made
    made.shutDown(5000)


@pytest.fixture
def selected(monkeypatch) -> list[str]:
    """The files File Explorer was asked to select, instead of asking it."""
    calls: list[str] = []
    monkeypatch.setattr(fileOpenService, "selectInExplorer", calls.append)
    return calls


def search(qtbot, view: SearchResultsView, parameters) -> None:
    view.showSearch(parameters)
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)


def menuOn(view: SearchResultsView, row: int):
    strip = view.filmStrip
    strip.scrollToRow(row)
    return view.imageActions.menuAt(strip.visualItemRect(strip.item(row)).center())


def choose(view: SearchResultsView, row: int, text: str) -> None:
    next(action for action in menuOn(view, row).actions() if action.text() == text).trigger()


def chooseAndWait(qtbot, view: SearchResultsView, row: int, text: str, start: str) -> str:
    """Choose `text` for the image at `row`; the news on the bar that starts with `start`."""
    with qtbot.waitSignal(view.statusMessage, timeout=5000,
                          check_params_cb=lambda news: news.startswith(start)) as said:
        choose(view, row, text)
    return said.args[0]


def duplicatesIn(folder: Path, *copies: int):
    """Pictures with as many files each as `copies` says; by default, one pair."""
    for seed, count in enumerate(copies or (2,), start=1):
        name = "abcdef"[seed - 1]
        picture = makePicture(folder / f"{name}.jpg", seed=seed)
        for number in range(1, count):
            saveCopy(picture, folder / f"{name} copy {number}.jpg", scale=0.9 - number / 10)
    parameters = withFolder(folder)
    parameters.kind = SearchKind.duplicates
    return parameters


# -------------------------------------------------------------------- menu --


def testAfterDuplicatesTheMenuDoesNotOfferToFindCopies(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))

    actions = menuOn(view, 1).actions()

    # Its copies are listed already: Find Copies of This Image would search for them again.
    assert [action.text() for action in actions] == [
        "Open Image Location in File Explorer", "", "Rotate Left", "Rotate Right", "",
        "Delete (Move to Recycle Bin)"]
    assert all(action.isEnabled() for action in actions if action.text())


def testAnImageThatWouldLoseQualityCannotBeRotated(qtbot, view, tmp_path) -> None:
    makeImages(tmp_path, "a.webp")
    search(qtbot, view, withFolder(tmp_path))

    actions = {action.text(): action for action in menuOn(view, 0).actions()}

    assert not actions[left].isEnabled() and not actions[right].isEnabled()
    assert "without losing quality" in actions[right].toolTip()
    assert actions[delete].isEnabled() and actions[location].isEnabled()


def testOpenImageLocationShowsThatImageInFileExplorer(qtbot, view, tmp_path, selected) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))
    image = view.filmStrip.imagePath(1)

    said = chooseAndWait(qtbot, view, 1, location, "Opened")

    assert selected == [str(image)]
    assert said == f"Opened the location of {image.name} in File Explorer."


@pytest.mark.parametrize("text, title", [
    (location, "Open Image Location"), (right, "Rotate Image"), (delete, "Delete Image")])
def testAnImageGoneSinceTheSearchIsAFailureInADialog(qtbot, view, tmp_path, selected, text,
                                                     title) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    search(qtbot, view, withFolder(tmp_path))
    qtbot.waitUntil(lambda: 0 in view.filmStrip.loaded, timeout=5000)  # read, so let go
    image.unlink()

    with qtbot.waitSignal(view.errorMessage, timeout=5000) as failure:
        choose(view, 0, text)

    assert failure.args[0] == title
    assert "no longer there" in failure.args[1] and selected == []
    assert view.found == [image]  # still listed: it may only have been moved


# ------------------------------------------------------------------ rotate --


def shownSize(view: SearchResultsView, row: int) -> tuple[int, int]:
    """The width and height of the picture drawn in the cell, less the clear part round it."""
    strip = view.filmStrip
    tile = strip.item(row).icon().pixmap(strip.tileSize()).toImage()
    middleX, middleY = tile.width() // 2, tile.height() // 2
    return (sum(tile.pixelColor(x, middleY).alpha() > 0 for x in range(tile.width())),
            sum(tile.pixelColor(middleX, y).alpha() > 0 for y in range(tile.height())))


def testRotatingTurnsTheFileAndThePictureShown(qtbot, view, tmp_path) -> None:
    image = makePicture(tmp_path / "a.png", seed=1, size=(240, 120))
    before = QImage(str(image))
    search(qtbot, view, withFolder(tmp_path))
    qtbot.waitUntil(lambda: shownSize(view, 0) == (240, 120), timeout=5000)

    said = chooseAndWait(qtbot, view, 0, right, "Rotated")

    assert said == "Rotated a.png to the right."
    qtbot.waitUntil(lambda: shownSize(view, 0) == (120, 240), timeout=5000)
    assert QImage(str(image)).pixelColor(119, 0) == before.pixelColor(0, 0)

    assert chooseAndWait(qtbot, view, 0, left, "Rotated") == "Rotated a.png to the left."
    qtbot.waitUntil(lambda: shownSize(view, 0) == (240, 120), timeout=5000)
    assert QImage(str(image)) == before


def testRotatingTwiceQuicklyTurnsItTwice(qtbot, view, tmp_path) -> None:
    image = makePicture(tmp_path / "a.png", seed=1)
    before = QImage(str(image))
    search(qtbot, view, withFolder(tmp_path))

    for _click in range(2):
        choose(view, 0, right)
    qtbot.waitUntil(lambda: not view.imageActions.tasks.isBusy(), timeout=5000)

    assert QImage(str(image)).pixelColor(239, 179) == before.pixelColor(0, 0)


def testTheSizeShownFollowsTheRotatedFile(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))
    image = view.filmStrip.imagePath(0)

    chooseAndWait(qtbot, view, 0, right, "Rotated")

    assert view.sizes[image] == image.stat().st_size


# ------------------------------------------------------------------ delete --


def testDeletingTakesTheImageOffAndShowsTheNextOne(qtbot, view, tmp_path, recycled) -> None:
    a, b, c = makeImages(tmp_path, "a.png", "b.png", "c.png")
    search(qtbot, view, withFolder(tmp_path))

    said = chooseAndWait(qtbot, view, 1, delete, "Moved")

    assert recycled == [b] and not b.exists()
    assert view.found == [a, c] == view.filmStrip.images()
    assert said == "Moved b.png to the Recycle Bin; currently viewing image 2 of 2."
    assert view.filmStrip.rowsInView() == (1, 1)  # c, where b was
    assert "1 was moved to the Recycle Bin; 2 left." in view.summaryLabel.text()


def testDeletingOneOfThreeCopiesKeepsTheOthers(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path, 3, 2))
    assert view.groupOf == [1, 1, 1, 2, 2]
    _gone, *others = view.found

    chooseAndWait(qtbot, view, 0, delete, "Moved")

    assert view.found == others and view.groupOf == [1, 1, 2, 2]


def testDeletingOneOfTwoCopiesTakesTheOtherOffTheListOnly(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path, 2, 2))
    gone, alone, *others = view.found

    said = chooseAndWait(qtbot, view, 0, delete, "Moved")

    assert alone.exists() and not gone.exists()
    assert view.found == others and view.groupOf == [1, 1]
    assert said == (f"Moved {gone.name} to the Recycle Bin, and took {alone.name} off the list, "
                    "as it has no copy left; currently viewing group 1 of 1, copy 1 of 2.")
    assert ("1 was moved to the Recycle Bin, and 1 image with no copy left was taken off the "
            "list too; 2 left.") in view.summaryLabel.text()


def testDeletingTheLastPairClearsTheResults(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))
    gone = view.found[0]

    said = chooseAndWait(qtbot, view, 0, delete, "Moved")

    assert said == (f"Moved {gone.name} to the Recycle Bin; no image found has a copy left, so "
                    "the search results were cleared.")
    assert view.found == [] and not view.filmStrip.isVisible()
    assert "Search Again" in view.summaryLabel.text()


def testDeletingOnALaterPageStaysThere(qtbot, view, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(appConfig, "imagesPerPage", 2)
    images = makeImages(tmp_path, *(f"{letter}.png" for letter in "abcde"))
    search(qtbot, view, withFolder(tmp_path))
    view.showPage(2)

    said = chooseAndWait(qtbot, view, 1, delete, "Moved d.png")
    assert said.endswith("currently viewing image 4 of 4.")
    assert view.filmStrip.images() == [images[2], images[4]]

    said = chooseAndWait(qtbot, view, 1, delete, "Moved e.png")  # the last: back to the one before
    assert said.endswith("currently viewing image 3 of 3.")


def testAnImageThatCannotBeDeletedStaysListed(qtbot, view, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    monkeypatch.setattr(fileChange, "pauseSeconds", 0)
    monkeypatch.setattr(recycleService, "sendToBin", lambda path: False)
    monkeypatch.setattr(recycleService, "hasRecycleBin", lambda path: False)
    search(qtbot, view, withFolder(tmp_path))

    with qtbot.waitSignal(view.errorMessage, timeout=5000) as failure:
        choose(view, 0, delete)

    assert failure.args[0] == "Delete Image" and "no Recycle Bin" in failure.args[1]
    assert view.found == [image] and image.exists()


def testAnImageDeletedAfterItsResultsWentIsStillReported(qtbot, view, tmp_path) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    search(qtbot, view, withFolder(tmp_path))
    view.clearResults()

    with qtbot.waitSignal(view.statusMessage) as said:
        view.onDeleted(image)

    assert said.args == ["Moved a.png to the Recycle Bin."]


def testTheCountsOnSearchParametersFollowADeletedImage(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    form, results = window.searchParametersView, window.searchResultsView
    form.folderSection.addFolders([tmp_path])
    qtbot.waitUntil(lambda: form.folderSection.countFor(tmp_path) == "2 png", timeout=5000)
    form.requestNameCount()
    qtbot.waitUntil(lambda: form.nameCounter.lastCount is not None, timeout=5000)
    form.startSearchButton.click()
    qtbot.waitUntil(lambda: results.filmStrip.count() == 2, timeout=5000)

    chooseAndWait(qtbot, results, 0, delete, "Moved")

    assert form.folderSection.countFor(tmp_path) == "1 png"
    qtbot.waitUntil(lambda: form.nameCounter.lastCount is not None
                    and form.nameCounter.lastCount.total == 1, timeout=5000)
    window.close()
