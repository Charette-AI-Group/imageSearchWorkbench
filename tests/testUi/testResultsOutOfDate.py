"""Tests for results that are no longer what the Search Parameters tab asks for.

The bug: with the search folders changed and the Search Results tab opened,
the tab still showed the last search's summary as if it were the search now
set up. It now says the search has changed since, and offers Search Again.
"""

from __future__ import annotations

import pytest
from searchFixtures import makeImages, withFolder

from imageSearchWorkbench.ui.mainWindow import MainWindow
from imageSearchWorkbench.ui.searchResults import resultsSummary
from imageSearchWorkbench.ui.searchResults.resultsSummary import changedSinceText
from imageSearchWorkbench.ui.searchResults.searchResultsView import (
    SearchResultsView,
    noSearchYet,
)


@pytest.fixture
def window(qtbot, tmp_path):
    """The window, with a search of folder A done: two images found."""
    makeImages(tmp_path / "A", "a1.png", "a2.png")
    makeImages(tmp_path / "B", "b1.png", "b2.png", "b3.png")
    made = MainWindow()
    qtbot.addWidget(made)
    made.show()
    made.searchParametersView.folderSection.addFolders([tmp_path / "A"])
    made.searchParametersView.startSearchButton.click()
    qtbot.waitUntil(lambda: made.searchResultsView.filmStrip.count() == 2, timeout=5000)
    yield made
    made.searchResultsView.shutDown(5000)
    made.searchParametersView.shutDown(5000)


def showTab(window: MainWindow, view) -> None:
    window.tabWidget.setCurrentWidget(view)


def testChangedFoldersAreNotShownAsTheSearchOnTheResultsTab(window, tmp_path) -> None:
    results = window.searchResultsView
    assert changedSinceText not in results.summaryLabel.text()  # as searched, so far
    showTab(window, window.searchParametersView)

    window.searchParametersView.folderSection.replaceFolder(0, [tmp_path / "B"])
    showTab(window, results)

    summary = results.summaryLabel.text()
    assert summary.startswith(f"<p><b>{changedSinceText}</b>")
    assert f'href="{resultsSummary.searchAgainLink}">Search Again</a>' in summary
    assert str(tmp_path / "A") in summary  # what is listed is still the search of A
    assert window.statusBar().currentMessage() == changedSinceText


def testComingBackToResultsStillShownSaysBothOnTheStatusBar(window, tmp_path) -> None:
    showTab(window, window.searchParametersView)
    window.searchParametersView.folderSection.addFolders([tmp_path / "B"])

    showTab(window, window.searchResultsView)

    # A's images are still in the search folders, so they stay listed.
    assert window.searchResultsView.filmStrip.count() == 2
    assert window.statusBar().currentMessage() == (
        "The search parameters have changed since this search; "
        "currently viewing image 1 of 2.")


def testSearchAgainSearchesAsTheFormIsSetNow(qtbot, window, tmp_path) -> None:
    results = window.searchResultsView
    showTab(window, window.searchParametersView)
    window.searchParametersView.folderSection.replaceFolder(0, [tmp_path / "B"])
    showTab(window, results)

    results.summaryLabel.linkActivated.emit(resultsSummary.searchAgainLink)

    assert window.tabWidget.currentWidget() is results
    qtbot.waitUntil(lambda: results.filmStrip.count() == 3, timeout=5000)
    summary = results.summaryLabel.text()
    assert changedSinceText not in summary
    assert str(tmp_path / "B") in summary


def testChangingTheFormBackTakesTheNoticeAway(window) -> None:
    results = window.searchResultsView
    nameEdit = window.searchParametersView.lookForSection.nameBox.nameEdit

    nameEdit.setText("a1")
    assert changedSinceText in results.summaryLabel.text()
    nameEdit.setText("")

    assert changedSinceText not in results.summaryLabel.text()


def testSearchAgainThatCannotRunLeavesTheFormInFrontSayingWhy(window) -> None:
    window.searchParametersView.folderSection.extensionsEdit.setText("")
    showTab(window, window.searchResultsView)

    window.searchResultsView.summaryLabel.linkActivated.emit(resultsSummary.searchAgainLink)

    assert window.tabWidget.currentWidget() is window.searchParametersView
    assert window.statusBar().currentMessage() == "List at least one file type to search."


def testNoSearchYetHasNothingToBeOutOfDateWith(qtbot, tmp_path) -> None:
    view = SearchResultsView()
    qtbot.addWidget(view)

    view.setForm(withFolder(tmp_path))

    assert view.summaryLabel.text() == noSearchYet
    assert not view.isOutOfDate()


def testTheNoticeComesFirstOnlyWhenAsked() -> None:
    lines = ["Folders: A and their subfolders"]

    plain = resultsSummary.summaryHtml(lines, "<b>Found 2 images.</b>")
    changed = resultsSummary.summaryHtml(lines, "<b>Found 2 images.</b>", changedSince=True)

    assert plain == ("<b>Searching for</b><ul><li>Folders: A and their subfolders</li></ul>"
                     "<b>Found 2 images.</b>")
    assert changed.startswith(f"<p><b>{changedSinceText}</b>")
    assert changed.endswith(plain)
