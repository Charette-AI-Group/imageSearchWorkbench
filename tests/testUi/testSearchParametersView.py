"""Tests for the Search Parameters tab and its sections."""

from __future__ import annotations

import datetime

import pytest
from PySide6.QtCore import QPoint, Qt
from searchFixtures import everythingSet

from imageSearchWorkbench.models.searchParameters import (
    SearchParameters,
    SimilarityMethod,
    SimilarityMode,
)
from imageSearchWorkbench.services import searchParametersService
from imageSearchWorkbench.ui.searchParameters.searchParametersView import SearchParametersView
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection

madeViews: list[SearchParametersView] = []


@pytest.fixture(autouse=True)
def shutDownViews():
    """Each view counts its folders on a thread; end those as the window does on close."""
    yield
    while madeViews:
        madeViews.pop().shutDown(5000)


def makeView(qtbot) -> SearchParametersView:
    view = SearchParametersView()
    qtbot.addWidget(view)
    madeViews.append(view)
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

    section.folderList.setCurrentItem(section.folderList.item(0))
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
    assert marked.font(0).italic() and "not found" in marked.toolTip(0)
    assert not section.folderList.item(0).font(0).italic()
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
    assert not item.font(0).italic() and "Double-click to change" in item.toolTip(0)
    assert not section.removeMissingButton.isEnabled()


def testEveryFolderSaysItCanBeChanged(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    assert "Double-click" in view.folderSection.folderList.item(0).toolTip(0)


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


def testFoldersAddedLaterGoInPathOrder(qtbot, tmp_path, monkeypatch) -> None:
    """Archives 2000 and 2004 listed, then 2001 to 2003 picked: they go between."""
    years = {year: tmp_path / "Archives" / str(year) for year in range(2000, 2005)}
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([years[2000], years[2004]])
    answerTheFolderDialogWith(monkeypatch, section, [years[2001], years[2002], years[2003]])

    section.addFolderButton.click()

    assert section.folders() == list(years.values())
    assert searchParametersService.loadParameters().folder.folders == list(years.values())


def testAChangedFolderMovesToItsPlaceInOrder(qtbot, tmp_path, monkeypatch) -> None:
    a, m, z, b = (tmp_path / name for name in "amzb")
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([a, m, z])
    answerTheFolderDialogWith(monkeypatch, section, [b])

    section.onFolderActivated(section.folderList.item(2))

    assert section.folders() == [a, b, m]


def testSortingKeepsTheSelectionAndTheMissingMarks(qtbot, tmp_path) -> None:
    early, late, gone = tmp_path / "2000", tmp_path / "2004", tmp_path / "2003"
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([early, late, gone])
    section.markMissing([gone])
    section.folderList.item(2).setSelected(True)  # 2004

    section.addFolders([tmp_path / "2001"])

    assert [item.text(0) for item in section.folderList.selectedItems()] == [str(late)]
    assert section.removeFolderButton.isEnabled()
    item = section.folderList.item(2)
    assert item.text(0) == str(gone) and item.font(0).italic()
    assert section.missingFolders() == [gone]


def testSavedFoldersAreShownInPathOrder(qtbot, tmp_path) -> None:
    parameters = SearchParameters()
    parameters.folder.folders = [tmp_path / "b", tmp_path / "a"]
    view = makeView(qtbot)

    view.folderSection.loadFrom(parameters)

    assert view.folderSection.folders() == [tmp_path / "a", tmp_path / "b"]


# ------------------------------------------------------- Images Found --


def touch(folder, *names: str) -> None:
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")


def countShown(qtbot, section, folder, expected: str) -> None:
    qtbot.waitUntil(lambda: section.countFor(folder) == expected, timeout=5000)


def testTheFolderListHasAnImagesFoundColumn(qtbot) -> None:
    table = makeView(qtbot).folderSection.folderList
    header = table.headerItem()
    assert [header.text(0), header.text(1)] == ["Folder", "Images Found"]
    assert table.textElideMode() == Qt.TextElideMode.ElideMiddle  # both ends of a long path


def testEachFolderShowsItsImageFilesByType(qtbot, tmp_path) -> None:
    touch(tmp_path, "a.jpg", "b.jpg", "c.png", "notes.txt")
    view = makeView(qtbot)
    section = view.folderSection
    section.extensionsEdit.setText("jpg, png")

    section.addFolders([tmp_path])

    assert section.countFor(tmp_path) == "Counting..."  # until the count comes back
    countShown(qtbot, section, tmp_path, "2 jpg, 1 png")
    tip = section.folderList.item(0).toolTip(1)
    assert tip.startswith("3 image files in this folder and its subfolders")


def testIncludeSubfoldersCountsAgain(qtbot, tmp_path) -> None:
    touch(tmp_path, "top.jpg", "1991/beach.jpg")
    view = makeView(qtbot)
    section = view.folderSection
    section.subfoldersCheck.setChecked(True)
    section.addFolders([tmp_path])
    countShown(qtbot, section, tmp_path, "2 jpg")

    section.subfoldersCheck.setChecked(False)

    countShown(qtbot, section, tmp_path, "1 jpg")


def testChangingFileTypesCountsAgainOnceTypingPauses(qtbot, tmp_path) -> None:
    touch(tmp_path, "a.jpg", "b.tif")
    view = makeView(qtbot)
    section = view.folderSection
    section.extensionsEdit.setText("jpg")
    section.addFolders([tmp_path])
    countShown(qtbot, section, tmp_path, "1 jpg")

    section.extensionsEdit.setText("jpg, tif")

    assert section.countFor(tmp_path) == "1 jpg"  # not mid-word
    countShown(qtbot, section, tmp_path, "1 jpg, 1 tif")


def testAFolderThatIsNotThereSaysSo(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    section = view.folderSection
    section.addFolders([tmp_path / "unplugged"])
    countShown(qtbot, section, tmp_path / "unplugged", "Not found")


def testAFolderWithoutImagesSaysNone(qtbot, tmp_path) -> None:
    touch(tmp_path, "notes.txt")
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    countShown(qtbot, view.folderSection, tmp_path, "None")


def testSavedFoldersAreCountedWhenShown(qtbot, tmp_path) -> None:
    touch(tmp_path, "a.png")
    parameters = SearchParameters()
    parameters.folder.folders = [tmp_path]
    parameters.folder.extensions = ("png",)
    view = makeView(qtbot)

    view.folderSection.loadFrom(parameters)

    countShown(qtbot, view.folderSection, tmp_path, "1 png")


# ------------------------------------------------- selecting folders --


def shownWithFolders(qtbot, tmp_path):
    folders = [tmp_path / name for name in ("1999", "2001", "2002")]
    view = makeView(qtbot)
    view.show()
    qtbot.waitExposed(view)
    section = view.folderSection
    section.addFolders(folders)
    table = section.folderList
    qtbot.waitUntil(lambda: table.visualItemRect(table.item(2)).isValid(), timeout=2000)
    return view, section, table, folders


def clickRow(qtbot, table, row: int, modifier=Qt.KeyboardModifier.NoModifier) -> None:
    qtbot.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, modifier,
                     table.visualItemRect(table.item(row)).center())


def nothingSelected(section) -> bool:
    table = section.folderList
    return (not table.selectedItems() and table.currentItem() is None
            and not section.removeFolderButton.isEnabled())


def testClickingEmptySpaceInTheListUnselectsAndLeavesNoFrame(qtbot, tmp_path) -> None:
    _view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 1)
    assert section.removeFolderButton.isEnabled()

    below = table.viewport().rect().bottomLeft() + QPoint(20, -5)
    qtbot.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=below)

    assert nothingSelected(section)


def testClickingOutsideTheListUnselects(qtbot, tmp_path) -> None:
    _view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 0)
    clickRow(qtbot, table, 2, Qt.KeyboardModifier.ShiftModifier)
    assert len(table.selectedItems()) == 3

    qtbot.mouseClick(section.extensionsEdit, Qt.MouseButton.LeftButton)

    assert nothingSelected(section)


def testClickingRemoveSelectedStillRemovesTheSelection(qtbot, tmp_path) -> None:
    _view, section, table, folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 1)

    qtbot.mouseClick(section.removeFolderButton, Qt.MouseButton.LeftButton)

    assert section.folders() == [folders[0], folders[2]]
    assert nothingSelected(section)  # no frame left on the row that moved up


def testClicksAreOnlyWatchedWhileSomethingIsSelected(qtbot, tmp_path) -> None:
    _view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    assert not table.watching
    clickRow(qtbot, table, 1)
    assert table.watching

    qtbot.mouseClick(section.extensionsEdit, Qt.MouseButton.LeftButton)

    assert not table.watching


def testClickingTheHeaderKeepsTheSelection(qtbot, tmp_path) -> None:
    _view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 1)

    qtbot.mouseClick(table.header().viewport(), Qt.MouseButton.LeftButton, pos=QPoint(10, 5))

    assert len(table.selectedItems()) == 1


# ---------------------------------------------- folders changed --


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
