"""A single row of image thumbnails, sized by how many there are.

The thumbnails share the strip's width, so a handful of images show large and
many show small. They never shrink below a minimum: once the share would be
smaller than that, the strip keeps the minimum and a horizontal scroll bar
appears instead. The strip's height follows the thumbnail size, so it takes no
more room than its images need.

Double-clicking an image (or pressing Enter on it) emits `imageActivated`
with its path; the strip does not decide what opening means.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListView,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QStyle,
    QWidget,
)

pathRole = Qt.ItemDataRole.UserRole
cellPadding = 12  # px around each thumbnail inside its cell
labelLines = 1


def thumbnailSize(count: int, availableWidth: int, minimum: int, maximum: int) -> int:
    """The thumbnail edge that lets `count` cells share `availableWidth`, within limits.

    Each cell is the thumbnail plus `cellPadding`. Below `minimum` the strip
    scrolls rather than shrinking further.
    """
    if count <= 0:
        return maximum
    share = availableWidth // count - cellPadding
    return max(minimum, min(maximum, share))


def squareTile(image: QImage) -> QPixmap:
    """`image` centred on a clear square, so tall and wide pictures take the same room.

    Without it each name sits right under its own picture, and a row mixing
    portrait and landscape images has its names at different heights.
    """
    edge = max(image.width(), image.height())
    tile = QPixmap(edge, edge)
    tile.fill(Qt.GlobalColor.transparent)
    painter = QPainter(tile)
    painter.drawImage((edge - image.width()) // 2, (edge - image.height()) // 2, image)
    painter.end()
    return tile


class FilmStrip(QListWidget):
    imageActivated = Signal(Path)

    def __init__(self, minimum: int, maximum: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.minimum = minimum
        self.maximum = maximum
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(False)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.placeholder = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        self.itemActivated.connect(self.onItemActivated)
        self.currentSize = 0
        self.fitThumbnails()

    def setImages(self, images: list[Path]) -> None:
        """Show `images` with a placeholder each, until setThumbnail brings the picture."""
        self.clear()
        for path in images:
            item = QListWidgetItem(self.placeholder, path.name)
            item.setData(pathRole, str(path))
            item.setToolTip(str(path))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.addItem(item)
        self.currentSize = 0  # force a re-fit: the count changed
        self.fitThumbnails()

    def images(self) -> list[Path]:
        return [Path(self.item(row).data(pathRole)) for row in range(self.count())]

    def setThumbnail(self, index: int, image: QImage) -> None:
        """Put the picture on item `index`; a null image keeps the placeholder."""
        item = self.item(index)
        if item is not None and not image.isNull():
            item.setIcon(QIcon(squareTile(image)))

    def thumbnailEdge(self) -> int:
        return self.currentSize

    def needsScrolling(self) -> bool:
        return self.count() * (self.currentSize + cellPadding) > self.availableWidth()

    def availableWidth(self) -> int:
        return max(0, self.width() - 2 * self.frameWidth())

    def fitThumbnails(self) -> None:
        """Size the thumbnails for the current count and width, and the strip to match."""
        size = thumbnailSize(self.count(), self.availableWidth(), self.minimum, self.maximum)
        if size == self.currentSize:
            return
        self.currentSize = size
        self.setIconSize(QSize(size, size))
        textHeight = self.fontMetrics().height() * labelLines
        self.setGridSize(QSize(size + cellPadding, size + textHeight + cellPadding))
        self.updateHeight()

    def updateHeight(self) -> None:
        # Room for the scroll bar is kept only when it shows, so it never covers the names.
        scrollBar = (self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
                     if self.needsScrolling() else 0)
        self.setFixedHeight(self.gridSize().height() + 2 * self.frameWidth() + scrollBar)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fitThumbnails()
            self.updateHeight()

    def onItemActivated(self, item: QListWidgetItem) -> None:
        self.imageActivated.emit(Path(item.data(pathRole)))
