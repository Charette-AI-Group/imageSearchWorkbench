"""Tests for step 1 of the Search Parameters tab, Where to Look: the search folders."""

from __future__ import annotations

from parametersViewHelpers import makeView, shutDownViews  # noqa: F401 - a fixture
from PySide6.QtCore import QPoint, Qt

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import browseFolderService, searchParametersService


def testStepOneIsWhereToLook(qtbot) -> None:
    section = makeView(qtbot).folderSection
    assert (section.numberLabel.text(), section.title()) == ("1", "Where to Look")


def testFileTypesWaitUnderMoreOptions(qtbot) -> None:
    view = makeView(qtbot)
    view.show()
    section = view.folderSection
    assert section.subfoldersCheck.isVisible()
    assert not section.extensionsEdit.isVisible()

    section.moreOptions.toggleButton.click()

    assert section.extensionsEdit.isVisible()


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

    assert asked == [("Add Search Folders", browseFolderService.picturesFolder())]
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
    view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 0)
    clickRow(qtbot, table, 2, Qt.KeyboardModifier.ShiftModifier)
    assert len(table.selectedItems()) == 3

    qtbot.mouseClick(view.lookForSection.nameBox.nameEdit, Qt.MouseButton.LeftButton)

    assert nothingSelected(section)


def testClickingRemoveSelectedStillRemovesTheSelection(qtbot, tmp_path) -> None:
    _view, section, table, folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 1)

    qtbot.mouseClick(section.removeFolderButton, Qt.MouseButton.LeftButton)

    assert section.folders() == [folders[0], folders[2]]
    assert nothingSelected(section)  # no frame left on the row that moved up


def testClicksAreOnlyWatchedWhileSomethingIsSelected(qtbot, tmp_path) -> None:
    view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    assert not table.watching
    clickRow(qtbot, table, 1)
    assert table.watching

    qtbot.mouseClick(view.lookForSection.nameBox.nameEdit, Qt.MouseButton.LeftButton)

    assert not table.watching


def testClickingTheHeaderKeepsTheSelection(qtbot, tmp_path) -> None:
    _view, section, table, _folders = shownWithFolders(qtbot, tmp_path)
    clickRow(qtbot, table, 1)

    qtbot.mouseClick(table.header().viewport(), Qt.MouseButton.LeftButton, pos=QPoint(10, 5))

    assert len(table.selectedItems()) == 1
