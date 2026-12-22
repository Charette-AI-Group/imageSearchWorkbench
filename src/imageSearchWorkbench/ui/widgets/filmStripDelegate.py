"""How a film-strip cell is drawn, and how its name is edited.

Drawing: Qt's own drawing for an icon view caps how wide an item may be, so a
full-width frame came out squeezed to the left. This sizes every cell to the
strip's frame and paints it itself: the picture centred, its name under it.
A cell may carry a caption, written before its name (Duplicates says which
group an image is in), and a detail, written after it (the file's size), and
may be shaded, so runs of cells stand apart.

Editing: the name opens in a FileNameEditor laid over the name, with its
message line over the bottom of the picture. The folder's names are read in
the background as it opens. Enter renames, unless the name has a problem;
Esc, or leaving with a name that has one, keeps the old name. The rename is
not done here: the strip asks for it (`renameRequested`) and is told back.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QAbstractItemModel,
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtGui import QKeyEvent, QPainter, QPalette
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from imageSearchWorkbench.services.renameService import namesInFolder
from imageSearchWorkbench.ui.widgets.fileNameEditor import FileNameEditor

if TYPE_CHECKING:
    from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip

pathRole = Qt.ItemDataRole.UserRole
captionRole = Qt.ItemDataRole.UserRole + 1  # str, written before the name
shadedRole = Qt.ItemDataRole.UserRole + 2  # bool, a tinted background
detailRole = Qt.ItemDataRole.UserRole + 3  # str, written after the name
captionSeparator = "  \u00b7  "  # a middle dot, spaced
shadeAlpha = 28  # of 255: the text colour over the background, faintly
cellPadding = 12  # px around each picture inside its cell
editorMinimumWidth = 280  # a name box narrower than this is hard to type in


def cellText(caption: str | None, name: str, detail: str | None) -> str:
    """The line under a picture: its caption, its name and its detail, those it has."""
    return captionSeparator.join(part for part in (caption, name, detail) if part)


class FilmStripDelegate(QStyledItemDelegate):
    def __init__(self, strip: FilmStrip) -> None:
        super().__init__(strip)
        self.strip = strip

    # ------------------------------------------------------------ drawing --

    def sizeHint(self, option: QStyleOptionViewItem,
                 index: QModelIndex | QPersistentModelIndex) -> QSize:
        tile = self.strip.tileSize()
        return QSize(tile.width() + cellPadding,
                     tile.height() + self.strip.labelHeight() + cellPadding)

    def frameRect(self, cell: QRect) -> QRect:
        tile = self.strip.tileSize()
        return QRect(cell.left() + (cell.width() - tile.width()) // 2,
                     cell.top() + cellPadding // 2, tile.width(), tile.height())

    def labelRect(self, cell: QRect) -> QRect:
        """Where a cell's name is written: the line under its picture."""
        return QRect(cell.left() + cellPadding // 2, self.frameRect(cell).bottom() + 1,
                     cell.width() - cellPadding, self.strip.labelHeight())

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex | QPersistentModelIndex) -> None:
        self.initStyleOption(option, index)
        if index.data(shadedRole):
            shade = option.palette.color(QPalette.ColorRole.Text)
            shade.setAlpha(shadeAlpha)
            painter.fillRect(option.rect, shade)
        style = option.widget.style() if option.widget else self.strip.style()
        # The selection and hover background, as the theme draws it.
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter,
                            option.widget)
        frame = self.frameRect(option.rect)
        pixmap = option.icon.pixmap(self.strip.tileSize())
        shown = pixmap.deviceIndependentSize().toSize()
        painter.drawPixmap(frame.left() + (frame.width() - shown.width()) // 2,
                           frame.top() + (frame.height() - shown.height()) // 2, pixmap)
        label = self.labelRect(option.rect)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        role = QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text
        painter.save()
        painter.setPen(option.palette.color(role))
        line = cellText(index.data(captionRole), option.text, index.data(detailRole))
        text = option.fontMetrics.elidedText(line, Qt.TextElideMode.ElideMiddle, label.width())
        painter.drawText(label, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, text)
        painter.restore()

    # ------------------------------------------------------------ editing --

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem,
                     index: QModelIndex | QPersistentModelIndex) -> QWidget:
        path = Path(index.data(pathRole))
        editor = FileNameEditor(path, parent)
        editor.focusLeft.connect(self.onEditorFocusLeft)
        self.strip.tasks.run(lambda: namesInFolder(path.parent), editor.setNames,
                             editor.setNamesUnread, owner=editor)
        return editor

    def setEditorData(self, editor: QWidget,
                      index: QModelIndex | QPersistentModelIndex) -> None:
        """Nothing to do: the editor starts from the file's own name."""

    def setModelData(self, editor: QWidget, model: QAbstractItemModel,
                     index: QModelIndex | QPersistentModelIndex) -> None:
        """Ask for the rename; the name shown changes once the file has been renamed."""
        if not isinstance(editor, FileNameEditor) or editor.ended:
            return
        editor.ended = True
        if not editor.isChanged():
            return
        problem = editor.problem()
        if problem:
            self.strip.renameAbandoned.emit(problem)
        else:
            self.strip.renameRequested.emit(index.row(), editor.newStem())

    def updateEditorGeometry(self, editor: QWidget, option: QStyleOptionViewItem,
                             index: QModelIndex | QPersistentModelIndex) -> None:
        """Over the name, as wide as is comfortable, its message line over the picture."""
        label = self.labelRect(option.rect)
        room = self.strip.viewport().width()
        width = min(room, max(label.width(), editorMinimumWidth))
        height = editor.sizeHint().height()
        left = max(0, min(label.center().x() - width // 2, room - width))
        top = label.bottom() + 2 - height
        editor.setGeometry(left, top, width, height)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if isinstance(watched, FileNameEditor) and isinstance(event, QKeyEvent) \
                and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and watched.problem():
                return True  # stay: the message says what to change
            if event.key() == Qt.Key.Key_Escape:
                watched.ended = True  # cancelled: closing must not count as leaving
        return super().eventFilter(watched, event)

    def onEditorFocusLeft(self) -> None:
        """Clicking elsewhere ends the edit, as in File Explorer."""
        editor = self.sender()
        if isinstance(editor, FileNameEditor) and not editor.ended and editor.isVisible():
            self.commitData.emit(editor)
            self.closeEditor.emit(editor, QAbstractItemDelegate.EndEditHint.NoHint)
