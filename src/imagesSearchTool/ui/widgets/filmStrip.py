"""A strip of image thumbnails, one line of them, sized by how many there are.

The strip runs vertically by default - a column down the side of its tab, as
long as the tab is tall - or horizontally as a row. Either way the thumbnails
share the strip's length, so a handful of images show large and many show
small. They never shrink below a minimum: once the share would be smaller than
that, the strip keeps the minimum and a scroll bar appears instead. The
strip's thickness follows the thumbnail size, so it takes no more room across
than its images need.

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


def thumbnailSize(
    count: int, availableLength: int, minimum: int, maximum: int, overhead: int = cellPadding
) -> int:
    """The thumbnail edge that lets `count` cells share `availableLength`, within limits.

    Each cell is the thumbnail plus `overhead` along the strip: the padding,
    and in a vertical strip the name under the picture as well. Below
    `minimum` the strip scrolls rather than shrinking further.
    """
    if count <= 0:
        return maximum
    share = availableLength // count - overhead
    return max(minimum, min(maximum, share))


def squareTile(image: QImage) -> QPixmap:
    """`image` centred on a clear square, so tall and wide pictures take the same room.

    Without it each name sits right under its own picture, and a strip mixing
    portrait and landscape images has its names out of line.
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

    def __init__(
        self,
        minimum: int,
        maximum: int,
        orientation: Qt.Orientation = Qt.Orientation.Vertical,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.minimum = minimum
        self.maximum = maximum
        self.orientation = orientation
        vertical = self.isVertical()
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.TopToBottom if vertical else QListView.Flow.LeftToRight)
        self.setWrapping(False)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        alongPolicy, acrossPolicy = (Qt.ScrollBarPolicy.ScrollBarAsNeeded,
                                     Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        if vertical:
            self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            self.setVerticalScrollBarPolicy(alongPolicy)
            self.setHorizontalScrollBarPolicy(acrossPolicy)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            self.setHorizontalScrollBarPolicy(alongPolicy)
            self.setVerticalScrollBarPolicy(acrossPolicy)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.placeholder = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        self.itemActivated.connect(self.onItemActivated)
        self.currentSize = 0
        self.fitThumbnails()

    def isVertical(self) -> bool:
        return self.orientation == Qt.Orientation.Vertical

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

    # ---------------------------------------------------------- sizing --

    def labelHeight(self) -> int:
        return self.fontMetrics().height() * labelLines

    def cellOverhead(self) -> int:
        """What a cell adds to its thumbnail along the strip."""
        return cellPadding + (self.labelHeight() if self.isVertical() else 0)

    def availableLength(self) -> int:
        length = self.height() if self.isVertical() else self.width()
        return max(0, length - 2 * self.frameWidth())

    def needsScrolling(self) -> bool:
        return self.count() * (self.currentSize + self.cellOverhead()) > self.availableLength()

    def fitThumbnails(self) -> None:
        """Size the thumbnails for the current count and length, and the strip to match."""
        size = thumbnailSize(self.count(), self.availableLength(), self.minimum, self.maximum,
                             self.cellOverhead())
        if size == self.currentSize:
            return
        self.currentSize = size
        self.setIconSize(QSize(size, size))
        self.setGridSize(QSize(size + cellPadding, size + self.labelHeight() + cellPadding))
        self.updateThickness()

    def updateThickness(self) -> None:
        """Make the strip as thick as one cell, plus its scroll bar while that shows.

        Room for the scroll bar is kept only when it shows, so it never covers
        the pictures or their names.
        """
        scrollBar = (self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
                     if self.needsScrolling() else 0)
        frame = 2 * self.frameWidth()
        if self.isVertical():
            self.setFixedWidth(self.gridSize().width() + frame + scrollBar)
        else:
            self.setFixedHeight(self.gridSize().height() + frame + scrollBar)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        size, old = event.size(), event.oldSize()
        lengthChanged = (size.height() != old.height() if self.isVertical()
                         else size.width() != old.width())
        if lengthChanged:
            self.fitThumbnails()
            self.updateThickness()

    def onItemActivated(self, item: QListWidgetItem) -> None:
        self.imageActivated.emit(Path(item.data(pathRole)))
