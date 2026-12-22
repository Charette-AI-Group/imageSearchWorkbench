"""Tests for the Search Results strip's right-click menu and opening images."""

from __future__ import annotations

from pathlib import Path

import pytest
from searchFixtures import makeImages, makePicture, saveCopy, withFolder

from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.services import fileOpenService
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView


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
    return view.imageActions.menuAt(strip.visualItemRect(strip.item(row)).center())


def duplicatesIn(folder: Path):
    picture = makePicture(folder / "a.jpg", seed=1)
    saveCopy(picture, folder / "a copy.jpg", scale=0.5)
    parameters = withFolder(folder)
    parameters.kind = SearchKind.duplicates
    return parameters


def testAfterDuplicatesTheMenuOffersOnlyTheImagesLocation(qtbot, view, tmp_path) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))

    menu = menuOn(view, 1)

    # Its copies are listed already: Find Copies of This Image would search for them again.
    assert [action.text() for action in menu.actions()] == [
        "Open Image Location in File Explorer"]


def testOpenImageLocationShowsThatImageInFileExplorer(qtbot, view, tmp_path, selected) -> None:
    search(qtbot, view, duplicatesIn(tmp_path))
    image = view.filmStrip.imagePath(1)

    with qtbot.waitSignal(view.statusMessage, timeout=5000) as said:  # asked off this thread
        menuOn(view, 1).actions()[0].trigger()

    assert selected == [str(image)]
    assert said.args == [f"Opened the location of {image.name} in File Explorer."]


def testAnImageGoneSinceTheSearchIsAFailureInADialog(qtbot, view, tmp_path, selected) -> None:
    (image,) = makeImages(tmp_path, "a.png")
    search(qtbot, view, withFolder(tmp_path))
    qtbot.waitUntil(lambda: 0 in view.filmStrip.loaded, timeout=5000)  # read, so let go
    image.unlink()

    with qtbot.waitSignal(view.errorMessage, timeout=5000) as failure:
        menuOn(view, 0).actions()[-1].trigger()

    assert failure.args[0] == "Open Image Location"
    assert "no longer there" in failure.args[1] and selected == []
