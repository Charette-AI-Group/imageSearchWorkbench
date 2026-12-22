"""Tests for the file's size, written after each name once a search compared what images show."""

from __future__ import annotations

from pathlib import Path

import pytest
from searchFixtures import makeImages, makePicture, saveCopy, withFolder

from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView
from imageSearchWorkbench.ui.widgets.filmStrip import captionRole, detailRole
from imageSearchWorkbench.ui.widgets.filmStripDelegate import cellText


@pytest.fixture
def view(qtbot):
    made = SearchResultsView()
    qtbot.addWidget(made)
    made.resize(900, 600)
    made.show()
    yield made
    made.shutDown(5000)


def search(qtbot, view: SearchResultsView, parameters) -> None:
    view.showSearch(parameters)
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)


def detailOf(view: SearchResultsView, row: int) -> str | None:
    return view.filmStrip.item(row).data(detailRole)


def kb(path: Path) -> str:
    return f"{-(-path.stat().st_size // 1024):,} KB"


def copiesIn(folder: Path) -> tuple[Path, Path]:
    picture = makePicture(folder / "a.jpg", seed=1)
    return picture, saveCopy(picture, folder / "a copy.jpg", scale=0.5)


def duplicates(folder: Path):
    parameters = withFolder(folder)
    parameters.kind = SearchKind.duplicates
    return parameters


def testTheLineReadsCaptionNameThenSize() -> None:
    assert cellText("Group 1 of 2, copy 1 of 2", "a.jpg", "12 KB") == (
        "Group 1 of 2, copy 1 of 2  \u00b7  a.jpg  \u00b7  12 KB")
    assert cellText(None, "a.jpg", "12 KB") == "a.jpg  \u00b7  12 KB"
    assert cellText("98 % alike", "a.jpg", None) == "98 % alike  \u00b7  a.jpg"
    assert cellText(None, "a.jpg", None) == "a.jpg"


def testDuplicatesGiveEachCopysSizeAfterItsName(qtbot, view, tmp_path) -> None:
    copiesIn(tmp_path)

    search(qtbot, view, duplicates(tmp_path))

    strip = view.filmStrip
    assert strip.count() == 2
    for row, image in enumerate(strip.images()):
        assert detailOf(view, row) == kb(image)
        assert strip.item(row).data(captionRole).startswith("Group 1 of 1")
    assert detailOf(view, 0) != detailOf(view, 1)  # the copy is half the size


def testASearchByNameAloneGivesNoSize(qtbot, view, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png")

    search(qtbot, view, withFolder(tmp_path))

    assert [detailOf(view, row) for row in range(2)] == [None, None]


def testARenamedImageKeepsItsSize(qtbot, view, tmp_path) -> None:
    copiesIn(tmp_path)
    search(qtbot, view, duplicates(tmp_path))
    old = view.filmStrip.imagePath(0)
    size = detailOf(view, 0)

    view.imageActions.renameImage(0, "renamed")
    qtbot.waitUntil(lambda: view.filmStrip.imagePath(0).stem == "renamed", timeout=5000)

    new = view.filmStrip.imagePath(0)
    assert view.sizes[new] == new.stat().st_size and old not in view.sizes
    view.showPage(1)  # drawn again from what the view keeps
    assert detailOf(view, view.filmStrip.images().index(new)) == size
