"""Tests for the Search Results tab."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from searchFixtures import makeImages, withFolder

from imagesSearchTool.ui.searchResults.searchResultsView import SearchResultsView


def makeView(qtbot) -> SearchResultsView:
    view = SearchResultsView()
    qtbot.addWidget(view)
    view.resize(900, 600)
    view.show()
    return view


def waitForSearch(qtbot, view: SearchResultsView) -> None:
    qtbot.waitUntil(lambda: not view.isBusy(), timeout=5000)


def testTheStripIsHiddenUntilImagesAreFound(qtbot) -> None:
    view = makeView(qtbot)
    assert not view.filmStrip.isVisible()
    assert "No search has been run yet" in view.summaryLabel.text()


def testFoundImagesFillTheStripWithTheirThumbnails(qtbot, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png", "c.png")
    view = makeView(qtbot)

    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    assert view.filmStrip.isVisible()
    assert view.filmStrip.images() == images
    assert "Found 3 images." in view.summaryLabel.text()
    assert "Double-click" in view.summaryLabel.text()
    assert view.filmStrip.item(0).icon().cacheKey() != view.filmStrip.placeholder.cacheKey()


def testNothingFoundSaysSoAndHidesTheStrip(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    with qtbot.waitSignal(view.statusMessage, timeout=5000,
                          check_params_cb=lambda message: message != "Searching..."):
        view.showSearch(withFolder(tmp_path))
    assert not view.filmStrip.isVisible()
    assert "No images matched" in view.summaryLabel.text()


def testCriteriaNotAppliedYetAreSaid(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png")
    parameters = withFolder(tmp_path)
    parameters.similarity.enabled = True
    view = makeView(qtbot)

    view.showSearch(parameters)
    waitForSearch(qtbot, view)

    assert "Not applied yet" in view.summaryLabel.text()
    assert "Similar or Duplicate Images" in view.summaryLabel.text()


def testANewSearchReplacesTheOldOne(qtbot, tmp_path) -> None:
    first = makeImages(tmp_path / "first", "a.png", "b.png")
    second = makeImages(tmp_path / "second", "c.png")
    view = makeView(qtbot)

    view.showSearch(withFolder(first[0].parent))
    view.showSearch(withFolder(second[0].parent))
    waitForSearch(qtbot, view)
    qtbot.wait(50)  # anything late from the first search would land now

    assert view.filmStrip.images() == second


def testDoubleClickOpensTheImageInTheDefaultViewer(qtbot, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    opened: list[str] = []
    monkeypatch.setattr(
        "imagesSearchTool.ui.searchResults.searchResultsView.QDesktopServices.openUrl",
        lambda url: opened.append(url.toLocalFile()) or True,
    )
    view = makeView(qtbot)
    view.showSearch(withFolder(tmp_path))
    waitForSearch(qtbot, view)

    strip = view.filmStrip
    qtbot.waitUntil(lambda: strip.visualItemRect(strip.item(0)).isValid(), timeout=2000)
    where = strip.visualItemRect(strip.item(0)).center()
    # As a real mouse sends it: the first click, then the double-click.
    qtbot.mouseClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=where)
    qtbot.mouseDClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=where)

    assert [Path(path) for path in opened] == [image]


def testAnImageGoneSinceTheSearchIsAFailureWithAReason(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    with qtbot.waitSignal(view.errorMessage) as failure:
        view.openImage(tmp_path / "deleted.jpg")
    assert failure.args[0] == "Open Image"
    assert "no longer there" in failure.args[1]


def testNoViewerIsAFailureWithAReason(qtbot, tmp_path, monkeypatch) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    monkeypatch.setattr(
        "imagesSearchTool.ui.searchResults.searchResultsView.QDesktopServices.openUrl",
        lambda url: False,
    )
    view = makeView(qtbot)
    with qtbot.waitSignal(view.errorMessage) as failure:
        view.openImage(image)
    assert "Default apps" in failure.args[1]


def testShuttingDownEndsTheThreads(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")
    view = makeView(qtbot)
    view.showSearch(withFolder(tmp_path))

    view.shutDown(5000)

    assert not view.isBusy()
    assert all(worker.isFinished() for worker in view.retiredWorkers)
