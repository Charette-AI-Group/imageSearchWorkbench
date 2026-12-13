"""Tests for the Search Parameters tab and its sections."""

from __future__ import annotations

import datetime

from PySide6.QtCore import Qt
from searchFixtures import everythingSet

from imageSearchWorkbench.models.searchParameters import (
    SearchParameters,
    SimilarityMethod,
    SimilarityMode,
)
from imageSearchWorkbench.services import searchParametersService
from imageSearchWorkbench.ui.searchParameters.searchParametersView import SearchParametersView
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection


def makeView(qtbot) -> SearchParametersView:
    view = SearchParametersView()
    qtbot.addWidget(view)
    return view


def testEverySectionIsShownInOrder(qtbot) -> None:
    view = makeView(qtbot)
    titles = [section.title() for section in view.sections]
    assert titles == [
        "Search Folders",
        "Date and EXIF Data",
        "Similar or Duplicate Images",
        "Search by Text Description (AI Model)",
    ]
    assert all(isinstance(section, SearchSection) for section in view.sections)


def testTheOptionalSectionsStartOff(qtbot) -> None:
    view = makeView(qtbot)
    assert not view.folderSection.isCheckable()
    for section in view.sections[1:]:
        assert section.isCheckable() and not section.isChecked()


def testTheFormReadsBackWhatItWasGiven(qtbot, tmp_path) -> None:
    """Every control round-trips, so no section loses a value on its way to a search."""
    view = makeView(qtbot)
    parameters = everythingSet(tmp_path)

    view.loadParameters(parameters)

    assert view.parameters() == parameters


def testAFolderIsListedOnce(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path, tmp_path])
    view.folderSection.addFolders([tmp_path])
    assert view.folderSection.folders() == [tmp_path]


def testRemoveSelectedNeedsASelection(qtbot, tmp_path) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.folderSection
    section.addFolders([tmp_path / "a", tmp_path / "b"])
    assert not section.removeFolderButton.isEnabled()

    section.folderList.setCurrentRow(0)
    section.removeFolderButton.click()

    assert section.folders() == [tmp_path / "b"]


def testTheReferenceImageIsOnlyAskedForWhenComparingToOne(qtbot) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.similaritySection
    section.setChecked(True)
    assert not section.referenceEdit.isEnabled()

    section.similarRadio.setChecked(True)

    assert section.referenceEdit.isEnabled()


def testTheThresholdSliderAndBoxAgree(qtbot) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.similaritySection
    section.thresholdSlider.setValue(66)
    assert section.thresholdSpin.value() == 66


def testStartSearchSendsTheCheckedParametersAndRemembersThem(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.dateExifSection.setChecked(True)
    view.dateExifSection.cameraMakeEdit.setText("Nikon")

    with qtbot.waitSignal(view.searchRequested) as sent:
        view.startSearchButton.click()

    parameters = sent.args[0]
    assert parameters.folder.folders == [tmp_path]
    assert parameters.dateExif.enabled and parameters.dateExif.cameraMake == "Nikon"
    assert searchParametersService.loadParameters() == parameters


def testAProblemIsReportedNotSent(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.textSearchSection.setChecked(True)
    sent: list[object] = []
    view.searchRequested.connect(sent.append)

    with qtbot.waitSignal(view.statusMessage) as status:
        view.startSearchButton.click()

    assert sent == []
    assert status.args == ["Type a description to search for."]


def testTheLastSearchIsThereOnTheNextLaunch(qtbot, tmp_path) -> None:
    saved = SearchParameters()
    saved.folder.folders = [tmp_path]
    saved.similarity.enabled = True
    saved.similarity.mode = SimilarityMode.duplicates
    saved.similarity.method = SimilarityMethod.aiEmbedding
    saved.dateExif.toDate = datetime.date(2026, 6, 30)
    searchParametersService.saveParameters(saved)

    assert makeView(qtbot).parameters() == saved


def testResetPutsTheDefaultsBack(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.loadParameters(everythingSet(tmp_path))

    view.resetButton.click()

    assert view.parameters() == SearchParameters()


def testMissingFoldersAreMarkedAndCanBeRemovedTogether(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    section = view.folderSection
    gone = tmp_path / "gone"
    section.addFolders([tmp_path, gone])
    assert not section.removeMissingButton.isEnabled()

    section.markMissing([gone])

    assert section.missingFolders() == [gone]
    marked = section.folderList.item(1)
    assert marked.font().italic() and "not found" in marked.toolTip()
    assert not section.folderList.item(0).font().italic()
    assert section.removeMissingButton.isEnabled()

    section.removeMissingButton.click()

    assert section.folders() == [tmp_path]
    assert not section.removeMissingButton.isEnabled()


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


def testTheFileNameTextIsTrimmedAndOptional(qtbot) -> None:
    view = makeView(qtbot)
    section = view.dateExifSection
    section.setChecked(True)
    assert view.parameters().dateExif.fileNameText == ""

    section.fileNameEdit.setText("  IMG_2041  ")

    assert view.parameters().dateExif.fileNameText == "IMG_2041"


def testTheFileNameFieldIsGreyedOutWithItsSection(qtbot) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.dateExifSection
    section.setChecked(False)
    assert not section.fileNameEdit.isEnabled()
    section.setChecked(True)
    assert section.fileNameEdit.isEnabled()


def answerTheFolderDialogWith(monkeypatch, section, answer):
    """Stand in for the folder dialog; records where it was asked to open."""
    asked: list = []

    def choose(title, start):
        asked.append((title, start))
        return answer

    monkeypatch.setattr(section, "chooseFolders", choose)
    return asked


def doubleClick(qtbot, listWidget, row: int) -> None:
    item = listWidget.item(row)
    qtbot.waitUntil(lambda: listWidget.visualItemRect(item).isValid(), timeout=2000)
    where = listWidget.visualItemRect(item).center()
    # As a real mouse sends it: the first click, then the double-click.
    qtbot.mouseClick(listWidget.viewport(), Qt.MouseButton.LeftButton, pos=where)
    qtbot.mouseDClick(listWidget.viewport(), Qt.MouseButton.LeftButton, pos=where)


def testDoubleClickingAFolderOpensTheDialogThereAndReplacesIt(qtbot, tmp_path, monkeypatch) -> None:
    first, second, child = tmp_path / "first", tmp_path / "second", tmp_path / "second" / "child"
    child.mkdir(parents=True)
    first.mkdir()
    view = makeView(qtbot)
    view.show()
    section = view.folderSection
    section.addFolders([first, second])
    asked = answerTheFolderDialogWith(monkeypatch, section, [child])

    with qtbot.waitSignal(section.foldersChanged):
        doubleClick(qtbot, section.folderList, 1)

    assert asked == [("Change Search Folder", second)]
    assert section.folders() == [first, child]  # same place in the list
    assert searchParametersService.loadParameters().folder.folders == [first, child]


def testAParentFolderCanWidenTheSearch(qtbot, tmp_path, monkeypatch) -> None:
    child = tmp_path / "child"
    child.mkdir()
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([child])
    answerTheFolderDialogWith(monkeypatch, section, [tmp_path])

    section.onFolderActivated(section.folderList.item(0))

    assert section.folders() == [tmp_path]


def testCancellingTheDialogChangesNothing(qtbot, tmp_path, monkeypatch) -> None:
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([tmp_path])
    answerTheFolderDialogWith(monkeypatch, section, [])
    changes: list[None] = []
    section.foldersChanged.connect(lambda: changes.append(None))

    section.onFolderActivated(section.folderList.item(0))

    assert section.folders() == [tmp_path] and changes == []


def testChoosingAFolderAlreadyListedLeavesItListedOnce(qtbot, tmp_path, monkeypatch) -> None:
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([a, b, c])
    answerTheFolderDialogWith(monkeypatch, section, [a])

    section.onFolderActivated(section.folderList.item(2))

    assert section.folders() == [a, b]


def testAMissingFolderOpensTheDialogAtItsNearestParentAndLosesItsMark(
    qtbot, tmp_path, monkeypatch
) -> None:
    gone = tmp_path / "unplugged" / "photos"
    found = tmp_path / "found"
    found.mkdir()
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([gone])
    section.markMissing([gone])
    asked = answerTheFolderDialogWith(monkeypatch, section, [found])

    section.onFolderActivated(section.folderList.item(0))

    assert asked[0][1] == tmp_path
    assert section.folders() == [found]
    assert section.missingFolders() == []
    item = section.folderList.item(0)
    assert not item.font().italic() and "Double-click to change" in item.toolTip()
    assert not section.removeMissingButton.isEnabled()


def testEveryFolderSaysItCanBeChanged(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    assert "Double-click" in view.folderSection.folderList.item(0).toolTip()


def testAddFoldersAddsEveryFolderPicked(qtbot, tmp_path, monkeypatch) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    view = makeView(qtbot)
    section = view.folderSection
    asked = answerTheFolderDialogWith(monkeypatch, section, [a, b])

    section.addFolderButton.click()

    assert asked == [("Add Search Folders", None)]
    assert section.folders() == [a, b]
    assert section.addFolderButton.text() == "Add Folders..."
    assert "Ctrl-click" in section.addFolderButton.toolTip()


def testSeveralSubfoldersTakeTheFoldersPlaceInOrder(qtbot, tmp_path, monkeypatch) -> None:
    first, holidays, last = tmp_path / "first", tmp_path / "holidays", tmp_path / "last"
    beach, city = holidays / "beach", holidays / "city"
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([first, holidays, last])
    answerTheFolderDialogWith(monkeypatch, section, [beach, city])

    with qtbot.waitSignal(section.foldersChanged):
        section.onFolderActivated(section.folderList.item(1))

    assert section.folders() == [first, beach, city, last]
    assert searchParametersService.loadParameters().folder.folders == [first, beach, city, last]


def testAFolderCanBeKeptAndJoinedBySiblings(qtbot, tmp_path, monkeypatch) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([a])
    answerTheFolderDialogWith(monkeypatch, section, [a, b])

    section.onFolderActivated(section.folderList.item(0))

    assert section.folders() == [a, b]


def testPickedFoldersAlreadyListedAreNotListedTwice(qtbot, tmp_path, monkeypatch) -> None:
    a, b, c, d = (tmp_path / name for name in "abcd")
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([a, b, c])
    answerTheFolderDialogWith(monkeypatch, section, [a, d, d])

    section.onFolderActivated(section.folderList.item(2))

    assert section.folders() == [a, b, d]
