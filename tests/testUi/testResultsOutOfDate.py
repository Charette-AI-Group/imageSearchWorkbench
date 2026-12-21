"""Tests for results that are no longer what the Search Parameters tab asks for.

The bug: with the search folders changed and the Search Results tab opened,
the tab still showed the last search's summary as if it were the search now
set up. Now any change to the form clears the results, summary and all, and
the tab says why, with Search Again. Only asking for part of the same folders
keeps them: the images outside go, and the summary says how many.
"""

from __future__ import annotations

import pytest
from searchFixtures import makeImages, withFolder

from imageSearchWorkbench.services.searchOutcomeText import noneLeftStatus
from imageSearchWorkbench.ui.mainWindow import MainWindow
from imageSearchWorkbench.ui.searchResults import resultsSummary
from imageSearchWorkbench.ui.searchResults.searchResultsView import (
    SearchResultsView,
    noSearchYet,
)

clearedHtml = resultsSummary.changedHtml


@pytest.fixture
def window(qtbot, tmp_path):
    """The window, with a search of folder A, subfolders included, done: three images."""
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    makeImages(tmp_path / "A" / "sub", "s1.png")
    makeImages(tmp_path / "B", "b1.png", "b2.png", "b3.png")
    made = MainWindow()
    qtbot.addWidget(made)
    made.show()
    made.searchParametersView.folderSection.addFolders([tmp_path / "A"])
    made.searchParametersView.startSearchButton.click()
    qtbot.waitUntil(lambda: made.searchResultsView.filmStrip.count() == 3, timeout=5000)
    showTab(made, made.searchParametersView)
    yield made
    made.searchResultsView.shutDown(5000)
    made.searchParametersView.shutDown(5000)


def showTab(window: MainWindow, view) -> None:
    window.tabWidget.setCurrentWidget(view)


def assertCleared(window: MainWindow) -> None:
    results = window.searchResultsView
    assert results.summaryLabel.text() == clearedHtml
    assert results.found == [] and results.filmStrip.count() == 0
    assert not results.filmStrip.isVisible() and not results.pageBar.isVisible()


def testReplacingTheFolderClearsTheResultsAndTheirSummary(window, tmp_path) -> None:
    window.searchParametersView.folderSection.replaceFolder(0, [tmp_path / "B"])

    assertCleared(window)
    summary = window.searchResultsView.summaryLabel.text()
    assert "Searching for" not in summary and str(tmp_path / "A") not in summary
    assert f'href="{resultsSummary.searchAgainLink}">Search Again</a>' in summary
    # Said with what the form now does, as both happened at once.
    bar = window.statusBar().currentMessage()
    assert bar.startswith("Looks in B") and bar.endswith("; search results cleared.")
    showTab(window, window.searchResultsView)
    assert window.statusBar().currentMessage() == (
        "The search parameters have changed, so the search results were cleared.")


def testTypingANameClearsTheResultsForGood(window) -> None:
    nameEdit = window.searchParametersView.lookForSection.nameBox.nameEdit

    nameEdit.setText("a1")
    assertCleared(window)
    assert window.statusBar().currentMessage().endswith("; search results cleared.")
    nameEdit.setText("")

    assertCleared(window)  # the search shown went; changing back does not bring it back
    assert not window.statusBar().currentMessage().endswith("cleared.")  # said once


def testAddingAFolderClearsTheResults(window, tmp_path) -> None:
    window.searchParametersView.folderSection.addFolders([tmp_path / "B"])

    assertCleared(window)


def testNarrowingToASubfolderKeepsItsImages(window, tmp_path) -> None:
    results = window.searchResultsView

    window.searchParametersView.folderSection.replaceFolder(0, [tmp_path / "A" / "sub"])

    assert results.filmStrip.images() == [tmp_path / "A" / "sub" / "s1.png"]
    assert "2 were taken off with folders removed from the search folders; 1 left." in (
        results.summaryLabel.text())


def testSearchAgainSearchesAsTheFormIsSetNow(qtbot, window, tmp_path) -> None:
    results = window.searchResultsView
    window.searchParametersView.folderSection.replaceFolder(0, [tmp_path / "B"])
    showTab(window, results)

    results.summaryLabel.linkActivated.emit(resultsSummary.searchAgainLink)

    assert window.tabWidget.currentWidget() is results
    qtbot.waitUntil(lambda: results.filmStrip.count() == 3, timeout=5000)
    assert results.filmStrip.images()[0].parent == tmp_path / "B"
    assert str(tmp_path / "B") in results.summaryLabel.text()


def testSearchAgainThatCannotRunLeavesTheFormInFrontSayingWhy(window) -> None:
    window.searchParametersView.folderSection.extensionsEdit.setText("")
    showTab(window, window.searchResultsView)

    window.searchResultsView.summaryLabel.linkActivated.emit(resultsSummary.searchAgainLink)

    assert window.tabWidget.currentWidget() is window.searchParametersView
    assert window.statusBar().currentMessage() == "List at least one file type to search."


def testASearchThatFoundNothingIsClearedWhenAFolderGoes(qtbot, tmp_path) -> None:
    for name in ("E1", "E2"):
        (tmp_path / name).mkdir()
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    form = window.searchParametersView
    form.folderSection.addFolders([tmp_path / "E1", tmp_path / "E2"])
    form.startSearchButton.click()
    results = window.searchResultsView
    qtbot.waitUntil(lambda: not results.isSearching(), timeout=5000)
    assert "No images matched the search." in results.summaryLabel.text()

    form.folderSection.folderList.item(1).setSelected(True)
    form.folderSection.removeFolderButton.click()

    assert results.summaryLabel.text() == resultsSummary.noneLeftHtml(0)
    assert window.statusBar().currentMessage() == noneLeftStatus(0)
    results.shutDown(5000)
    form.shutDown(5000)


# ------------------------------------------------------- the view alone --


@pytest.fixture
def view(qtbot):
    made = SearchResultsView()
    qtbot.addWidget(made)
    made.show()
    yield made
    made.shutDown(5000)


def testAChangedFormStopsASearchStillRunning(qtbot, view, tmp_path) -> None:
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    view.showSearch(withFolder(tmp_path / "A"))

    news = view.setForm(withFolder(tmp_path / "B"))

    assert news == "Search results cleared."
    assert not view.isSearching()
    qtbot.wait(300)  # the stopped search may still report: it must not be shown
    assert view.summaryLabel.text() == clearedHtml and view.filmStrip.count() == 0


def testTheSameFormLeavesTheResultsAlone(qtbot, view, tmp_path) -> None:
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    view.showSearch(withFolder(tmp_path / "A"))
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)

    assert view.setForm(withFolder(tmp_path / "A")) == ""
    assert view.filmStrip.count() == 2 and "Found 2 images." in view.summaryLabel.text()


def testFoldersNarrowedDuringASearchThatLeaveNothingClearItWhenItFinishes(
        qtbot, view, tmp_path) -> None:
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    (tmp_path / "B").mkdir()
    parameters = withFolder(tmp_path / "A")
    parameters.folder.folders.append(tmp_path / "B")

    view.showSearch(parameters)
    view.keepFolders([tmp_path / "B"])
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)

    assert view.found == [] and view.filmStrip.count() == 0
    assert view.summaryLabel.text() == resultsSummary.noneLeftHtml(2)


def testRemovingOneFolderOfTwoKeepsTheSummaryOfWhatIsLeft(qtbot, view, tmp_path) -> None:
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    makeImages(tmp_path / "B", "b1.png")
    parameters = withFolder(tmp_path / "A")
    parameters.folder.folders.append(tmp_path / "B")
    view.showSearch(parameters)
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)

    assert view.setForm(withFolder(tmp_path / "A")) == ""
    view.keepFolders([tmp_path / "A"])

    assert view.filmStrip.count() == 2
    assert "Found 3 images." in view.summaryLabel.text()  # still described: two are left


def testWithNoSearchShownThereIsNothingToClear(view, tmp_path) -> None:
    assert view.setForm(withFolder(tmp_path)) == ""
    assert view.summaryLabel.text() == noSearchYet
