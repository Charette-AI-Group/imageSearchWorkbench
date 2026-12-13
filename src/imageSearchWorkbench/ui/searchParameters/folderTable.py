"""The Search Folders table: each folder, and the image files found in it.

The folder column takes the room that is left and shortens a long path in
the middle, so both ends stay readable; the Images Found column is always as
wide as its widest count, so a count is never cut off.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTreeWidget, QTreeWidgetItem, QWidget

folderColumn, countColumn = 0, 1
countAlignment = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


class FolderTable(QTreeWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setColumnCount(2)
        self.setHeaderLabels(["Folder", "Images Found"])
        self.headerItem().setTextAlignment(countColumn, countAlignment)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionsMovable(False)
        header.setSectionResizeMode(folderColumn, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(countColumn, QHeaderView.ResizeMode.ResizeToContents)

    def count(self) -> int:
        return self.topLevelItemCount()

    def item(self, row: int) -> QTreeWidgetItem | None:
        return self.topLevelItem(row)

    def items(self) -> list[QTreeWidgetItem]:
        return [self.topLevelItem(row) for row in range(self.topLevelItemCount())]

    def row(self, item: QTreeWidgetItem) -> int:
        return self.indexOfTopLevelItem(item)

    def itemFor(self, folderText: str) -> QTreeWidgetItem | None:
        found = self.findItems(folderText, Qt.MatchFlag.MatchExactly, folderColumn)
        return found[0] if found else None

    def addRow(self, folderText: str, tip: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([folderText, ""])
        item.setToolTip(folderColumn, tip)
        item.setTextAlignment(countColumn, countAlignment)
        self.addTopLevelItem(item)
        return item

    def takeRow(self, row: int) -> QTreeWidgetItem:
        return self.takeTopLevelItem(row)

    @staticmethod
    def setCount(item: QTreeWidgetItem, text: str, tip: str) -> None:
        item.setText(countColumn, text)
        item.setToolTip(countColumn, tip)

    def sortRows(self, key: Callable[[QTreeWidgetItem], object]) -> None:
        """Put the rows in `key` order, keeping what is selected and the current row."""
        current = self.currentItem()
        selected = set(map(id, self.selectedItems()))
        items = self.items()
        order = sorted(items, key=key)
        if order == items:
            return
        self.blockSignals(True)  # the same rows, only moved
        while self.topLevelItemCount():
            self.takeTopLevelItem(0)
        self.addTopLevelItems(order)
        for item in order:
            item.setSelected(id(item) in selected)
        if current is not None:
            self.setCurrentItem(current, folderColumn, QItemSelectionModel.SelectionFlag.NoUpdate)
        self.blockSignals(False)
