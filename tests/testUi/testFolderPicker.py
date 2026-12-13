"""Tests for picking several folders at once.

The Windows dialog itself cannot be driven from a test run; Qt's dialog, which
stands in for it, can, and so can the choice between them.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QFileDialog, QFileSystemModel

from imageSearchWorkbench.ui.dialogs import folderPicker


def testQtsDialogPicksSeveralFoldersWithCtrlAndShift(qtbot, tmp_path) -> None:
    dialog = folderPicker.makeQtFolderDialog(None, "Add Search Folders", tmp_path)
    qtbot.addWidget(dialog)
    for name in ("listView", "treeView"):
        view = dialog.findChild(QAbstractItemView, name)
        assert view.selectionMode() == QAbstractItemView.SelectionMode.ExtendedSelection
    assert dialog.fileMode() == QFileDialog.FileMode.Directory


def openOnThreeFolders(qtbot, tmp_path):
    for name in ("beach", "city", "mountains"):
        (tmp_path / name).mkdir()
    dialog = folderPicker.makeQtFolderDialog(None, "Add Search Folders", tmp_path)
    qtbot.addWidget(dialog)
    dialog.show()
    view = dialog.findChild(QAbstractItemView, "listView")
    model = dialog.findChild(QFileSystemModel)
    qtbot.waitUntil(lambda: model.rowCount(model.index(str(tmp_path))) == 3, timeout=5000)

    def click(name: str, modifier=Qt.KeyboardModifier.NoModifier) -> None:
        qtbot.waitUntil(lambda: view.visualRect(model.index(str(tmp_path / name))).isValid(),
                        timeout=2000)
        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, modifier,
                         view.visualRect(model.index(str(tmp_path / name))).center())

    return dialog, click


def chosenNames(dialog) -> list[str]:
    return sorted(Path(chosen).name for chosen in dialog.selectedFiles())


def testCtrlClickingPicksEachFolderClicked(qtbot, tmp_path) -> None:
    dialog, click = openOnThreeFolders(qtbot, tmp_path)

    click("beach")
    click("mountains", Qt.KeyboardModifier.ControlModifier)

    assert chosenNames(dialog) == ["beach", "mountains"]


def testShiftClickingPicksTheRunBetween(qtbot, tmp_path) -> None:
    dialog, click = openOnThreeFolders(qtbot, tmp_path)

    click("beach")
    click("mountains", Qt.KeyboardModifier.ShiftModifier)

    assert chosenNames(dialog) == ["beach", "city", "mountains"]


def testWindowsUsesItsOwnDialog(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(folderPicker.sys, "platform", "win32")
    monkeypatch.setattr(folderPicker, "chooseWithWindows",
                        lambda owner, title, start: [tmp_path / "a", tmp_path / "b"])
    monkeypatch.setattr(folderPicker, "chooseWithQt", lambda *args: [])

    assert folderPicker.chooseFolders(None, "Pick", tmp_path) == [tmp_path / "a", tmp_path / "b"]


def testQtsDialogStandsInWhenTheWindowsOneFails(monkeypatch, tmp_path) -> None:
    def broken(owner, title, start):
        raise OSError("no folder dialog here")

    monkeypatch.setattr(folderPicker.sys, "platform", "win32")
    monkeypatch.setattr(folderPicker, "chooseWithWindows", broken)
    monkeypatch.setattr(folderPicker, "chooseWithQt", lambda parent, title, start: [tmp_path])

    assert folderPicker.chooseFolders(None, "Pick", None) == [tmp_path]


def testOtherSystemsUseQtsDialog(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(folderPicker.sys, "platform", "linux")
    monkeypatch.setattr(folderPicker, "chooseWithWindows",
                        lambda *args: (_ for _ in ()).throw(AssertionError("not on Linux")))
    monkeypatch.setattr(folderPicker, "chooseWithQt", lambda parent, title, start: [tmp_path])

    assert folderPicker.chooseFolders(None, "Pick", None) == [tmp_path]
