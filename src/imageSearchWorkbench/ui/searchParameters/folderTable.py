"""The Search Folders table: each folder, and the image files found in it.

The folder column takes the room that is left and shortens a long path in
the middle, so both ends stay readable; the Images Found column is always as
wide as its widest count, so a count is never cut off.

A selection only lasts while you work with the table. Clicking an empty part
of it, or anywhere else in the window, unselects everything, and takes away
the frame Qt draws around the current row too; otherwise that frame lingers
on a row nothing is selected in. Widgets that act on the selection (Remove
Selected) are named with `keepSelectionFor`, so clicking them keeps it.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QItemSelectionModel, QObject, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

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
        self.keepers: list[QWidget] = []
        self.watching = False
        self.itemSelectionChanged.connect(self.watchClicksWhileSelected)
        self.currentItemChanged.connect(self.watchClicksWhileSelected)

    # -------------------------------------------------------- selection --

    def keepSelectionFor(self, *widgets: QWidget) -> None:
        """Clicking these keeps the selection: they are what acts on it."""
        self.keepers.extend(widgets)

    def watchClicksWhileSelected(self, *_args: object) -> None:
        """See every click in the app, to catch the ones outside the table, while it matters.

        Only while a row is selected or framed: watching runs on every event the
        app gets, so it is not left on for nothing.
        """
        wanted = bool(self.selectedItems()) or self.currentItem() is not None
        if wanted != self.watching:
            app = QApplication.instance()
            if wanted:
                app.installEventFilter(self)
            else:
                app.removeEventFilter(self)
            self.watching = wanted

    def unselectAll(self) -> None:
        """No row selected, and no current row framed."""
        self.clearSelection()
        self.selectionModel().clearCurrentIndex()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        super().mousePressEvent(event)
        if self.itemAt(event.position().toPoint()) is None:
            self.unselectAll()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (event.type() == QEvent.Type.MouseButtonPress and isinstance(watched, QWidget)
                and self.isElsewhereInWindow(watched)):
            self.unselectAll()
        return False  # only watching: the click goes on to where it was meant

    def isElsewhereInWindow(self, widget: QWidget) -> bool:
        """In this table's window, but not the table itself or one of its keepers.

        Clicks in other windows (a dialog, a menu) are not about the table.
        """
        if widget.window() is not self.window():
            return False
        return not any(owner is widget or owner.isAncestorOf(widget)
                       for owner in (self, *self.keepers))

    # ------------------------------------------------------------- rows --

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
