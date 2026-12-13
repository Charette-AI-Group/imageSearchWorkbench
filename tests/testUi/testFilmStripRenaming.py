"""Tests for renaming images from the film strip's names."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import QAbstractItemView, QApplication

from imageSearchWorkbench.ui.widgets.fileNameEditor import FileNameEditor, hintText
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip

editing = QAbstractItemView.State.EditingState


@pytest.fixture
def folder(tmp_path) -> Path:
    for name in ("IMG_1.jpg", "IMG_2.jpg", "Beach.jpg", "Beach.png"):
        (tmp_path / name).write_bytes(b"")
    return tmp_path


@pytest.fixture
def strip(qtbot, folder):
    made = FilmStrip(80, 192)
    qtbot.addWidget(made)
    made.resize(700, 500)
    made.show()
    qtbot.waitExposed(made)
    made.setImages([folder / "IMG_1.jpg", folder / "IMG_2.jpg"])
    yield made
    made.shutDown(5000)


def startEditing(qtbot, strip: FilmStrip, row: int = 0) -> FileNameEditor:
    strip.setCurrentRow(row)
    qtbot.keyClick(strip, Qt.Key.Key_F2)
    editor = strip.findChild(FileNameEditor)
    assert editor is not None
    qtbot.waitUntil(lambda: editor.names is not None, timeout=5000)  # the folder was read
    return editor


def typeName(qtbot, editor: FileNameEditor, name: str) -> None:
    editor.nameEdit.clear()
    qtbot.keyClicks(editor.nameEdit, name)


def press(qtbot, editor: FileNameEditor, key: Qt.Key) -> None:
    qtbot.keyClick(editor.nameEdit, key)


def testF2EditsTheNameButNotTheExtension(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)

    assert editor.nameEdit.text() == "IMG_1" and editor.nameEdit.selectedText() == "IMG_1"
    assert editor.extensionLabel.text() == ".jpg"
    assert editor.messageLabel.text() == hintText


def testANameTakenInTheFolderIsShownAndEnterWaits(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    requested: list = []
    strip.renameRequested.connect(lambda row, stem: requested.append((row, stem)))

    typeName(qtbot, editor, "beach")
    press(qtbot, editor, Qt.Key.Key_Return)

    assert editor.messageLabel.text() == "beach.jpg already exists in this folder."
    assert strip.state() == editing and editor.isVisible()  # still being edited
    assert requested == []


def testTheSameNameWithAnotherExtensionIsFree(qtbot, strip) -> None:
    """Beach.png is there, but the image is a .jpg: Beach.jpg is taken, not Beach.png."""
    editor = startEditing(qtbot, strip, row=1)
    typeName(qtbot, editor, "IMG_1")
    assert "already exists" in editor.messageLabel.text()
    typeName(qtbot, editor, "Sunset")
    assert editor.messageLabel.text() == hintText


def testEnterOnAFreeNameAsksForTheRename(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    typeName(qtbot, editor, "Sunset")

    with qtbot.waitSignal(strip.renameRequested) as signal:
        press(qtbot, editor, Qt.Key.Key_Return)

    assert signal.args == [0, "Sunset"]
    assert strip.state() != editing
    assert strip.item(0).text() == "IMG_1.jpg"  # until the file has been renamed


def testEscapeKeepsTheOldName(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    asked: list = []
    strip.renameRequested.connect(lambda *args: asked.append(args))
    strip.renameAbandoned.connect(asked.append)
    typeName(qtbot, editor, "Sunset")

    press(qtbot, editor, Qt.Key.Key_Escape)

    assert strip.state() != editing and asked == []


def leave(editor: FileNameEditor) -> None:
    """What clicking elsewhere does to the name box."""
    QApplication.sendEvent(editor.nameEdit, QFocusEvent(QEvent.Type.FocusOut,
                                                        Qt.FocusReason.MouseFocusReason))


def testClickingAwayRenamesToAFreeName(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    typeName(qtbot, editor, "Sunset")

    with qtbot.waitSignal(strip.renameRequested) as signal:
        leave(editor)

    assert signal.args == [0, "Sunset"]


def testClickingAwayFromATakenNameKeepsTheOldOneAndSaysWhy(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    typeName(qtbot, editor, "Beach")

    with qtbot.waitSignal(strip.renameAbandoned) as signal:
        leave(editor)

    assert signal.args == ["Beach.jpg already exists in this folder."]
    assert strip.state() != editing


def testAnUnchangedNameAsksForNothing(qtbot, strip) -> None:
    editor = startEditing(qtbot, strip)
    asked: list = []
    strip.renameRequested.connect(lambda *args: asked.append(args))

    press(qtbot, editor, Qt.Key.Key_Return)

    qtbot.waitUntil(lambda: strip.state() != editing, timeout=2000)  # Qt closes it next turn
    assert asked == []


def testClickingTheNameOfTheSelectedImageEdits(qtbot, strip) -> None:
    strip.setCurrentRow(0)
    cell = strip.visualRect(strip.model().index(0, 0))
    name = strip.itemDelegate().labelRect(cell).center()

    qtbot.mouseClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=name)

    qtbot.waitUntil(lambda: strip.findChild(FileNameEditor) is not None, timeout=3000)


def testClickingThePictureOfTheSelectedImageDoesNotEdit(qtbot, strip) -> None:
    strip.setCurrentRow(0)
    cell = strip.visualRect(strip.model().index(0, 0))

    qtbot.mouseClick(strip.viewport(), Qt.MouseButton.LeftButton, pos=cell.center())

    qtbot.wait(QApplication.doubleClickInterval() + 200)
    assert strip.findChild(FileNameEditor) is None


def testARenamedImageShowsItsNewName(qtbot, strip, folder) -> None:
    strip.setImagePath(0, folder / "Sunset.jpg")

    assert strip.item(0).text() == "Sunset.jpg"
    assert strip.item(0).toolTip() == str(folder / "Sunset.jpg")
    assert strip.images()[0] == folder / "Sunset.jpg"


def testAFolderThatCannotBeReadIsSaidAndOnlyTheNameIsChecked(qtbot, tmp_path) -> None:
    gone = tmp_path / "gone"
    made = FilmStrip(80, 192)
    qtbot.addWidget(made)
    made.resize(700, 500)
    made.show()
    made.setImages([gone / "IMG_1.jpg"])
    made.setCurrentRow(0)
    qtbot.keyClick(made, Qt.Key.Key_F2)
    editor = made.findChild(FileNameEditor)

    qtbot.waitUntil(lambda: editor.namesUnread, timeout=5000)

    assert "could not be read" in editor.messageLabel.text()
    made.shutDown(5000)
