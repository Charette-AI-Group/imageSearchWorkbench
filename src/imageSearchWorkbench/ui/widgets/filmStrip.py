"""A strip of image thumbnails, one line of them.

Vertical (the default) is a feed: every image is as wide as the strip, in a
4:3 frame whose height is capped so a whole image always fits on screen, one
under the other, and the strip scrolls through them.

Horizontal is a row sized by count: the thumbnails share the strip's width,
so a few show large and many small; below a minimum they stop shrinking and
the row scrolls instead. Its height follows the thumbnail size.

Either way pictures are read on demand. The strip says which rows it is
showing or about to (`thumbnailsWanted`), and at what size; whoever reads them
hands each back through `setThumbnail`. Rows scrolled far away give their
picture up again, so memory stays bounded however many images there are.

The scroll bar's arrows and page clicks land on the start of an image: an
arrow moves one image on or back, a page as many whole images as fit on
screen. The mouse wheel and dragging the slider still scroll smoothly.

Double-clicking an image (or pressing Enter on it) emits `imageActivated`
with its path; the strip does not decide what opening means.
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPalette, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSlider,
    QListView,
    QListWidget,
    QListWidgetItem,
    QScrollBar,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

pathRole = Qt.ItemDataRole.UserRole
cellPadding = 12  # px around each picture inside its cell
labelLines = 1
feedAspect = 3 / 4  # height over width of a feed frame: most photographs are 4:3
defaultBudgetPixels = 64 * 1024 * 1024  # decoded pictures kept at once, about 256 MB


def thumbnailSize(
    count: int, availableLength: int, minimum: int, maximum: int, overhead: int = cellPadding
) -> int:
    """The square edge that lets `count` cells share `availableLength`, within limits.

    Each cell is the thumbnail plus `overhead` along the strip. Below `minimum`
    the strip scrolls rather than shrinking further.
    """
    if count <= 0:
        return maximum
    share = availableLength // count - overhead
    return max(minimum, min(maximum, share))


def feedTileSize(viewWidth: int, viewHeight: int, labelHeight: int, minimum: int) -> QSize:
    """The frame each picture of a vertical feed fits into.

    As wide as the strip; 4:3, unless that would be taller than the strip can
    show with the name under it, in which case as tall as it can show.
    """
    width = max(minimum, viewWidth - cellPadding)
    room = viewHeight - labelHeight - cellPadding
    height = max(minimum, min(round(width * feedAspect), room))
    return QSize(width, height)


def snappedStep(value: int, step: int, cells: int, forward: bool, maximum: int) -> int:
    """Where a scroll step from `value` lands: the start of a cell, `cells` cells on.

    Cells are `step` long and start at multiples of it. Going back from part-way
    into a cell first reaches that cell's own start. The end of the scroll
    range may come before the last cell's start; the step stops there.
    """
    if step <= 0:
        return value
    first = value // step + cells if forward else math.ceil(value / step) - cells
    return max(0, min(maximum, first * step))


def fitTile(image: QImage, width: int, height: int) -> QPixmap:
    """`image` centred on a clear `width` x `height` tile.

    Every cell then holds the same size of picture, so the names line up and
    tall and wide pictures take the same room.
    """
    tile = QPixmap(width, height)
    tile.fill(Qt.GlobalColor.transparent)
    painter = QPainter(tile)
    painter.drawImage((width - image.width()) // 2, (height - image.height()) // 2, image)
    painter.end()
    return tile


class FilmStripDelegate(QStyledItemDelegate):
    """Draws a cell as the strip's frame size says: the picture centred, its name under it.

    Qt's own drawing for an icon view caps how wide an item may be, so a
    full-width frame came out squeezed to the left. This sizes every cell to
    the frame and paints it itself.
    """

    def __init__(self, strip: FilmStrip) -> None:
        super().__init__(strip)
        self.strip = strip

    def sizeHint(self, option: QStyleOptionViewItem,
                 index: QModelIndex | QPersistentModelIndex) -> QSize:
        tile = self.strip.tileSize()
        return QSize(tile.width() + cellPadding,
                     tile.height() + self.strip.labelHeight() + cellPadding)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex | QPersistentModelIndex) -> None:
        self.initStyleOption(option, index)
        style = option.widget.style() if option.widget else self.strip.style()
        # The selection and hover background, as the theme draws it.
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter,
                            option.widget)
        tile = self.strip.tileSize()
        rect = option.rect
        frame = QRect(rect.left() + (rect.width() - tile.width()) // 2,
                      rect.top() + cellPadding // 2, tile.width(), tile.height())
        pixmap = option.icon.pixmap(tile)
        shown = pixmap.deviceIndependentSize().toSize()
        painter.drawPixmap(frame.left() + (frame.width() - shown.width()) // 2,
                           frame.top() + (frame.height() - shown.height()) // 2, pixmap)
        label = QRect(rect.left() + cellPadding // 2, frame.bottom() + 1,
                      rect.width() - cellPadding, self.strip.labelHeight())
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        role = QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text
        painter.save()
        painter.setPen(option.palette.color(role))
        text = option.fontMetrics.elidedText(option.text, Qt.TextElideMode.ElideMiddle,
                                             label.width())
        painter.drawText(label, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, text)
        painter.restore()


class FilmStrip(QListWidget):
    imageActivated = Signal(Path)
    # (rows, width, height): read these pictures at this size, most wanted first.
    thumbnailsWanted = Signal(list, int, int)

    def __init__(
        self,
        minimum: int,
        maximum: int,
        orientation: Qt.Orientation = Qt.Orientation.Vertical,
        budgetPixels: int = defaultBudgetPixels,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.minimum = minimum
        self.maximum = maximum
        self.orientation = orientation
        self.budgetPixels = budgetPixels
        self.tile = QSize()
        self.loaded: dict[int, QSize] = {}  # row -> the size its picture was read at
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setWrapping(False)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setItemDelegate(FilmStripDelegate(self))
        self.setupDirection()
        self.placeholder = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        self.itemActivated.connect(self.onItemActivated)
        self.alongScrollBar().valueChanged.connect(self.requestVisibleThumbnails)
        self.alongScrollBar().actionTriggered.connect(self.onScrollAction)
        self.fitThumbnails()

    def setupDirection(self) -> None:
        asNeeded = Qt.ScrollBarPolicy.ScrollBarAsNeeded
        never = Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        perPixel = QAbstractItemView.ScrollMode.ScrollPerPixel
        if self.isVertical():
            self.setFlow(QListView.Flow.TopToBottom)
            self.setVerticalScrollMode(perPixel)
            self.setVerticalScrollBarPolicy(asNeeded)
            self.setHorizontalScrollBarPolicy(never)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        else:
            self.setFlow(QListView.Flow.LeftToRight)
            self.setHorizontalScrollMode(perPixel)
            self.setHorizontalScrollBarPolicy(asNeeded)
            self.setVerticalScrollBarPolicy(never)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def isVertical(self) -> bool:
        return self.orientation == Qt.Orientation.Vertical

    def alongScrollBar(self) -> QScrollBar:
        return self.verticalScrollBar() if self.isVertical() else self.horizontalScrollBar()

    # ------------------------------------------------------------ images --

    def setImages(self, images: list[Path]) -> None:
        """Show `images` with a placeholder each, until setThumbnail brings the picture."""
        self.clear()
        self.loaded.clear()
        for path in images:
            item = QListWidgetItem(self.placeholder, path.name)
            item.setData(pathRole, str(path))
            item.setToolTip(str(path))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.addItem(item)
        self.tile = QSize()  # force a re-fit: the count changed
        self.fitThumbnails()

    def images(self) -> list[Path]:
        return [Path(self.item(row).data(pathRole)) for row in range(self.count())]

    def setThumbnail(self, index: int, width: int, height: int, image: QImage) -> None:
        """Put the picture read for row `index` on it.

        One read for a size the strip has since left is dropped: a fresh
        request at the new size is already on its way. A null image keeps the
        placeholder, and is not asked for again.
        """
        item = self.item(index)
        if item is None or QSize(width, height) != self.tile:
            return
        if not image.isNull():
            item.setIcon(QIcon(fitTile(image, width, height)))
        self.loaded[index] = QSize(width, height)

    def thumbnailEdge(self) -> int:
        """The width of the picture frame (its edge, for the square frames of a row)."""
        return self.tile.width()

    def tileSize(self) -> QSize:
        return QSize(self.tile)

    # ---------------------------------------------------------- sizing --

    def labelHeight(self) -> int:
        return self.fontMetrics().height() * labelLines

    def scrollBarExtent(self) -> int:
        return self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)

    def cellLength(self, tile: QSize) -> int:
        """How much of the strip's length one cell takes."""
        if self.isVertical():
            return tile.height() + self.labelHeight() + cellPadding
        return tile.width() + cellPadding

    def availableLength(self) -> int:
        length = self.height() if self.isVertical() else self.width()
        return max(0, length - 2 * self.frameWidth())

    def needsScrolling(self, tile: QSize | None = None) -> bool:
        tile = self.tile if tile is None else tile
        return self.count() * self.cellLength(tile) > self.availableLength()

    def fittedTile(self) -> QSize:
        """The picture frame for the current count and size of the strip."""
        frame = 2 * self.frameWidth()
        if not self.isVertical():
            edge = thumbnailSize(self.count(), self.availableLength(), self.minimum,
                                 self.maximum)
            return QSize(edge, edge)
        width, height = self.width() - frame, self.height() - frame
        tile = feedTileSize(width, height, self.labelHeight(), self.minimum)
        if self.needsScrolling(tile):
            # The scroll bar will take its share of the width; fit to what is left.
            tile = feedTileSize(width - self.scrollBarExtent(), height, self.labelHeight(),
                                self.minimum)
        return tile

    def fitThumbnails(self) -> None:
        """Size the frames for the current count and size of the strip, and the strip to match."""
        tile = self.fittedTile()
        if tile == self.tile:
            return
        self.tile = tile
        self.setIconSize(tile)
        self.setGridSize(QSize(tile.width() + cellPadding,
                               tile.height() + self.labelHeight() + cellPadding))
        if not self.isVertical():
            self.updateThickness()
        self.requestVisibleThumbnails()

    def updateThickness(self) -> None:
        """A row is as tall as one cell, plus its scroll bar only while that shows."""
        scrollBar = self.scrollBarExtent() if self.needsScrolling() else 0
        self.setFixedHeight(self.gridSize().height() + 2 * self.frameWidth() + scrollBar)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fitThumbnails()

    # --------------------------------------------------------- scrolling --

    def cellStep(self) -> int:
        """How far apart the images are along the strip."""
        return self.gridSize().height() if self.isVertical() else self.gridSize().width()

    def onScrollAction(self, action: int) -> None:
        """Land the scroll bar's arrow and page steps on the start of an image.

        Runs before the step is applied, so the position set here is the one
        the strip moves to. Other actions (dragging, the wheel) are left alone.
        """
        bar, step = self.alongScrollBar(), self.cellStep()
        perPage = max(1, self.availableLength() // max(1, step))
        moves = {QAbstractSlider.SliderAction.SliderSingleStepAdd: (1, True),
                 QAbstractSlider.SliderAction.SliderSingleStepSub: (1, False),
                 QAbstractSlider.SliderAction.SliderPageStepAdd: (perPage, True),
                 QAbstractSlider.SliderAction.SliderPageStepSub: (perPage, False)}
        for kind, (cells, forward) in moves.items():
            if action == kind.value:
                bar.setSliderPosition(
                    snappedStep(bar.value(), step, cells, forward, bar.maximum()))
                return

    # --------------------------------------------------- reading on demand --

    def visibleRows(self) -> range:
        """The rows on screen now, worked out from the scroll position."""
        if not self.count() or self.tile.isEmpty():
            return range(0)
        step = self.cellStep()
        first = self.alongScrollBar().value() // max(1, step)
        shown = math.ceil(self.availableLength() / max(1, step)) + 1
        return range(first, min(self.count(), first + shown))

    def requestVisibleThumbnails(self, *_args: object) -> None:
        """Ask for the pictures on screen, then a screenful either side; let far ones go."""
        visible = self.visibleRows()
        if not visible:
            return
        ahead = len(visible)
        wanted = list(visible)
        for distance in range(1, ahead + 1):  # nearest first, both directions
            wanted += [row for row in (visible.stop - 1 + distance, visible.start - distance)
                       if 0 <= row < self.count()]
        self.releaseFarRows(visible)
        missing = [row for row in wanted if self.loaded.get(row) != self.tile]
        self.thumbnailsWanted.emit(missing, self.tile.width(), self.tile.height())

    def keptRows(self, visible: range) -> range:
        """The rows whose pictures stay in memory: as many around the screen as fit the budget."""
        perPicture = max(1, self.tile.width() * self.tile.height())
        keep = max(3 * len(visible), self.budgetPixels // perPicture)
        margin = max(0, (keep - len(visible)) // 2)
        return range(max(0, visible.start - margin), min(self.count(), visible.stop + margin))

    def releaseFarRows(self, visible: range) -> None:
        kept = self.keptRows(visible)
        for row in [row for row in self.loaded if row not in kept]:
            del self.loaded[row]
            item = self.item(row)
            if item is not None:
                item.setIcon(self.placeholder)

    def onItemActivated(self, item: QListWidgetItem) -> None:
        self.imageActivated.emit(Path(item.data(pathRole)))
