"""Tests for the Search Parameters tab as a whole: its steps, summary and Start Search."""

from __future__ import annotations

import datetime

from parametersViewHelpers import makeView, shutDownViews  # noqa: F401 - a fixture
from PySide6.QtWidgets import QLabel
from searchFixtures import everythingSet, makeImages

from imageSearchWorkbench.models.searchParameters import (
    SearchKind,
    SearchParameters,
    SimilarityMethod,
)
from imageSearchWorkbench.services import recentNamesService, searchParametersService
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection


def testTheTabReadsAsThreeNumberedSteps(qtbot) -> None:
    view = makeView(qtbot)
    assert all(isinstance(section, SearchSection) for section in view.sections)
    assert [(section.numberLabel.text(), section.title()) for section in view.sections] == [
        ("1", "Where to Look"), ("2", "What to Look For"), ("3", "Narrow It Down")]


def testStartSearchSendsTheParametersAndRemembersThem(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.narrowSection.cameraMakeEdit.setText("Nikon")

    with qtbot.waitSignal(view.searchRequested) as sent:
        view.startSearchButton.click()

    parameters = sent.args[0]
    assert parameters.folder.folders == [tmp_path]
    assert parameters.filters.cameraMake == "Nikon"
    assert searchParametersService.loadParameters() == parameters


def testAProblemIsReportedNotSent(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.lookForSection.cards[SearchKind.description].click()
    sent: list[object] = []
    view.searchRequested.connect(sent.append)

    with qtbot.waitSignal(view.statusMessage) as status:
        view.startSearchButton.click()

    assert sent == []
    assert status.args == ["Type a description to search for."]


def testTheLastSearchIsThereOnTheNextLaunch(qtbot, tmp_path) -> None:
    saved = SearchParameters()
    saved.folder.folders = [tmp_path]
    saved.fileNameText = "Andy;Andie"
    saved.kind = SearchKind.duplicates
    saved.similarity.method = SimilarityMethod.aiEmbedding
    saved.filters.toDate = datetime.date(2026, 6, 30)
    searchParametersService.saveParameters(saved)

    assert makeView(qtbot).parameters() == saved


def testEnterInFileNameContainsStartsTheSearch(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    nameEdit = view.lookForSection.nameBox.nameEdit
    nameEdit.setText("Andy")

    with qtbot.waitSignal(view.searchRequested) as sent:
        nameEdit.returnPressed.emit()

    assert sent.args[0].fileNameText == "Andy"


def testEnterInTheDescriptionStartsTheSearch(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.lookForSection.cards[SearchKind.description].click()
    view.lookForSection.descriptionPanel.queryEdit.setText("a red canoe")

    with qtbot.waitSignal(view.searchRequested):
        view.lookForSection.descriptionPanel.queryEdit.returnPressed.emit()


def testASearchedNameIsOfferedUnderRecent(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    nameBox = view.lookForSection.nameBox
    nameBox.setText(" Louise*Francois ")
    view.startSearchButton.click()
    nameBox.setText("")

    nameBox.fillRecentMenu()
    actions = nameBox.recentMenu.actions()
    assert [action.text() for action in actions] == ["Louise*Francois"]
    actions[0].trigger()

    assert nameBox.text() == "Louise*Francois"
    assert recentNamesService.loadRecentNames() == ["Louise*Francois"]


def testAnEmptyNameIsNotRemembered(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.startSearchButton.click()
    assert recentNamesService.loadRecentNames() == []


def testWithNoRecentNamesTheMenuSaysSo(qtbot) -> None:
    nameBox = makeView(qtbot).lookForSection.nameBox
    nameBox.fillRecentMenu()
    actions = nameBox.recentMenu.actions()
    assert len(actions) == 1 and not actions[0].isEnabled()


def statusSpy(view) -> list[str]:
    said: list[str] = []
    view.statusMessage.connect(said.append)
    return said


def testTheStatusBarSaysWhatIsMissingThenWhatTheSearchWillDo(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    said = statusSpy(view)
    assert view.summary == "Add at least one search folder."

    view.folderSection.addFolders([tmp_path / "Holidays"])
    view.lookForSection.nameBox.setText("Andy;Andie")

    assert said[-1].startswith("Looks in Holidays and its subfolders")
    assert said[-1].endswith('whose name contains "Andy" or "Andie".')


def testTheStatusBarFollowsTheFilters(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    said = statusSpy(view)
    view.folderSection.addFolders([tmp_path])
    view.narrowSection.requireGpsCheck.setChecked(True)
    assert said[-1].endswith("with a GPS location.")


def testTheRoomBesideTheButtonsIsFree(qtbot) -> None:
    view = makeView(qtbot)
    row = view.layout().itemAt(1).layout()
    widgets = [row.itemAt(index).widget() for index in range(row.count())]
    assert [widget for widget in widgets if widget] == [view.resetButton,
                                                        view.startSearchButton]
    assert view.findChild(QLabel, "searchSummaryLabel") is None


def testResetSaysBothThingsInOneLine(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    said = statusSpy(view)

    view.resetButton.click()

    assert said == ["Search parameters reset to their defaults; add at least one search "
                    "folder."]


def testComingBackToTheTabSaysWhatTheSearchWillDo(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path / "Holidays"])
    view.show()
    view.hide()
    said = statusSpy(view)

    view.show()

    assert said == [view.summary] and view.summary.startswith("Looks in Holidays")


def testTheImageCountIsAddedWhileTheSentenceIsStillShown(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "a.png", "b.png", "c.png")
    view = makeView(qtbot)
    view.show()
    said = statusSpy(view)

    view.folderSection.addFolders([tmp_path])

    qtbot.waitUntil(lambda: "(3 images)" in said[-1], timeout=5000)
    assert said[-1] == view.summary


def testTheImageCountNeverCoversOtherNews(qtbot, tmp_path) -> None:
    """A folder warning, say, said after the sentence but before the count came."""
    makeImages(tmp_path, "a.png", "b.png", "c.png")
    view = makeView(qtbot)
    view.show()
    said = statusSpy(view)
    view.folderSection.addFolders([tmp_path])
    view.reportStatus("1 saved search folder no longer exists.")

    qtbot.waitUntil(lambda: "(3 images)" in view.summary, timeout=5000)

    assert said[-1] == "1 saved search folder no longer exists."


def testTheNameCountFollowsTheTyping(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "Andy.png", "andie.png", "Gray.png")
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    nameBox = view.lookForSection.nameBox
    qtbot.waitUntil(lambda: nameBox.countLabel.text() == "Any name: all 3 images",
                    timeout=5000)

    nameBox.setText("Andy;Andie")

    assert nameBox.countLabel.text() == "Any name: all 3 images"  # still typing
    qtbot.waitUntil(lambda: nameBox.countLabel.text() == "Matches 2 of 3 images",
                    timeout=5000)
    assert "(3 images)" in view.summary


def testNoFoldersMeansNoCount(qtbot, tmp_path) -> None:
    makeImages(tmp_path, "Andy.png")
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    nameBox = view.lookForSection.nameBox
    qtbot.waitUntil(lambda: nameBox.countLabel.text() != "", timeout=5000)

    view.folderSection.clearFolders()
    view.requestNameCount()

    assert nameBox.countLabel.text() == ""


def testTheFormReadsBackWhatItWasGiven(qtbot, tmp_path) -> None:
    """Every control round-trips, so no section loses a value on its way to a search."""
    view = makeView(qtbot)
    parameters = everythingSet(tmp_path)

    view.loadParameters(parameters)

    assert view.parameters() == parameters


def testResetPutsTheDefaultsBack(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.loadParameters(everythingSet(tmp_path))

    view.resetButton.click()

    assert view.parameters() == SearchParameters()


def testChangingTheFoldersSavesThemStraightAway(qtbot, tmp_path) -> None:
    """Without pressing Start Search, and before the app closes."""
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    assert searchParametersService.loadParameters().folder.folders == [tmp_path]

    view.folderSection.clearFolders()
    assert searchParametersService.loadParameters().folder.folders == []


def testShowingTheSavedFoldersDoesNotCountAsAChange(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    changes: list[None] = []
    view.folderSection.foldersChanged.connect(lambda: changes.append(None))

    view.loadParameters(everythingSet(tmp_path))

    assert changes == []


def testShuttingDownKeepsTheWholeForm(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.loadParameters(everythingSet(tmp_path))

    view.shutDown(1000)

    assert searchParametersService.loadParameters() == everythingSet(tmp_path)


def testTheFolderCheckMarksWhatIsGoneAndSaysSo(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    gone = tmp_path / "gone"
    view.folderSection.addFolders([tmp_path, gone])

    with qtbot.waitSignal(view.statusMessage, timeout=5000) as status:
        view.checkFolders()

    assert view.folderSection.missingFolders() == [gone]
    assert status.args[0].startswith("1 saved search folder no longer exists.")
    qtbot.waitUntil(lambda: view.folderCheckWorker is None, timeout=5000)


def testNoFoldersMeansNoCheck(qtbot) -> None:
    view = makeView(qtbot)
    view.checkFolders()
    assert view.folderCheckWorker is None


def testEveryChangeToTheFoldersSaysWhatTheyAreNow(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    section = view.folderSection
    said: list[list] = []
    view.searchFoldersChanged.connect(said.append)

    section.addFolders([tmp_path / "a", tmp_path / "b"])
    section.folderList.item(0).setSelected(True)
    section.removeSelected()
    section.clearFoldersButton.click()

    assert said == [[tmp_path / "a", tmp_path / "b"], [tmp_path / "b"], []]


def testResetToDefaultsSaysTheFoldersAreNone(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path / "a"])

    with qtbot.waitSignal(view.searchFoldersChanged, timeout=1000) as changed:
        view.resetButton.click()

    assert changed.args == [[]]


def testShowingSavedFoldersIsNotAChange(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    said: list = []
    view.searchFoldersChanged.connect(said.append)
    parameters = view.parameters()
    parameters.folder.folders = [tmp_path / "a"]

    view.loadParameters(parameters)

    assert said == []
