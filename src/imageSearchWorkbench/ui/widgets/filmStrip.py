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

`viewChanged(first, last)` says which rows are in view whenever that changes:
in a feed, the one image most on screen; in a row, every image at least half
on screen.

A name can be edited, as in File Explorer: click the name of the selected
image, or press F2 (FilmStripDelegate draws the cells and hosts the editor).
The strip does not rename files either: it emits `renameRequested`, and is
told the new path with `setImagePath` once the file has been renamed.
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, QPersistentModelIndex, QPoint, QSize, Qt, Signal
from PySide6.QtGui import (
    QIcon,
    QImage,
    QMouseEvent,
    QPainter,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSlider,
    QListView,
    QListWidget,
    QListWidgetItem,
    QScrollBar,
    QSizePolicy,
    QStyle,
    QWidget,
)

from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.ui.widgets.filmStripDelegate import (
    FilmStripDelegate,
    captionRole,
    cellPadding,
    detailRole,
    pathRole,
    shadedRole,
)

__all__ = ["FilmStrip", "captionRole", "cellPadding", "detailRole", "feedTileSize", "fitTile",
           "pathRole", "shadedRole", "snappedStep", "thumbnailSize"]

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


def rowsInView(value: int, step: int, length: int, count: int,
               single: bool) -> tuple[int, int] | None:
    """The rows in view, (first, last), with the strip scrolled to `value`.

    Cells are `step` long and `length` of the strip shows. With `single` (a
    feed, one image to a screen) only the row most on screen counts, the
    earlier of two equal ones. Otherwise every row at least half on screen
    does, or the one most on screen if none is.
    """
    if count <= 0 or step <= 0 or length <= 0:
        return None
    shown: list[tuple[int, int]] = []  # (row, how much of it is on screen)
    row = max(0, value // step)
    while row < count and row * step < value + length:
        shown.append((row, min((row + 1) * step, value + length) - max(row * step, value)))
        row += 1
    if not shown:
        return None
    most = max(shown, key=lambda entry: (entry[1], -entry[0]))[0]
    if single:
        return most, most
    mostly = [row for row, part in shown if 2 * part >= step]
    return (mostly[0], mostly[-1]) if mostly else (most, most)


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


class FilmStrip(QListWidget):
    imageActivated = Signal(Path)
    # (rows, width, height): read these pictures at this size, most wanted first.
    thumbnailsWanted = Signal(list, int, int)
    # (row, new name without extension): rename that image's file.
    renameRequested = Signal(int, str)
    # Why an edited name was not used: the edit ended with a name that has a problem.
    renameAbandoned = Signal(str)
    # (first, last): the rows now in view; sent when they change.
    viewChanged = Signal(int, int)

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
        self.viewed: tuple[int, int] | None = None  # the rows last said to be in view
        self.pendingRow: int | None = None  # to put at the start once the strip is shown
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setWrapping(False)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setItemDelegate(FilmStripDelegate(self))
        self.setEditTriggers(QAbstractItemView.EditTrigger.SelectedClicked
                             | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.tasks = TaskRunner(self)  # reads the folder's names for the name editor
        self.setupDirection()
        self.placeholder = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        self.itemActivated.connect(self.onItemActivated)
        self.alongScrollBar().valueChanged.connect(self.requestVisibleThumbnails)
        self.alongScrollBar().valueChanged.connect(self.reportView)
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

    def setImages(self, images: list[Path], captions: list[str] | None = None,
                  shaded: list[bool] | None = None, details: list[str] | None = None) -> None:
        """Show `images` with a placeholder each, until setThumbnail brings the picture.

        `captions` are written before the names, `details` after them, and
        `shaded` cells are tinted.
        """
        self.clear()
        self.loaded.clear()
        for row, path in enumerate(images):
            item = QListWidgetItem(self.placeholder, path.name)
            item.setData(pathRole, str(path))
            if captions:
                item.setData(captionRole, captions[row])
            if shaded:
                item.setData(shadedRole, shaded[row])
            if details:
                item.setData(detailRole, details[row])
            item.setToolTip(str(path))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            self.addItem(item)
        self.tile = QSize()  # force a re-fit: the count changed
        self.viewed = None  # new images: say what is in view even if it is row 0 again
        self.pendingRow = None
        self.fitThumbnails()
        self.reportView()

    def images(self) -> list[Path]:
        return [Path(self.item(row).data(pathRole)) for row in range(self.count())]

    def imagePath(self, row: int) -> Path | None:
        item = self.item(row)
        return Path(item.data(pathRole)) if item is not None else None

    def setImagePath(self, row: int, path: Path) -> None:
        """The image at `row` was renamed: show and keep its new name."""
        item = self.item(row)
        if item is not None:
            item.setText(path.name)
            item.setData(pathRole, str(path))
            item.setToolTip(str(path))

    def refreshImage(self, row: int, detail: str = "") -> None:
        """The file at `row` was changed: read its picture again, the old one staying until
        then, and write `detail` after its name."""
        item = self.item(row)
        if item is not None:
            item.setData(detailRole, detail)
            self.loaded.pop(row, None)
            self.requestVisibleThumbnails()

    # ---------------------------------------------------------- renaming --

    def edit(self, index: QModelIndex | QPersistentModelIndex,
             trigger: QAbstractItemView.EditTrigger | None = None,
             event: QEvent | None = None) -> bool:
        """Start renaming on F2, or on a click on the name of the selected image only.

        A click on its picture selects it, and two open it; only the name is
        for renaming, as in File Explorer.
        """
        if trigger is None:
            return super().edit(index)
        if (trigger == QAbstractItemView.EditTrigger.SelectedClicked
                and isinstance(event, QMouseEvent)
                and not self.isOnName(index, event.position().toPoint())):
            return False
        return super().edit(index, trigger, event)

    def isOnName(self, index: QModelIndex | QPersistentModelIndex, point: QPoint) -> bool:
        delegate = self.itemDelegate()
        return isinstance(delegate, FilmStripDelegate) and delegate.labelRect(
            self.visualRect(index)).contains(point)

    def shutDown(self, waitMilliseconds: int) -> None:
        self.tasks.shutDown(waitMilliseconds)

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
        self.reportView()

    def updateThickness(self) -> None:
        """A row is as tall as one cell, plus its scroll bar only while that shows."""
        scrollBar = self.scrollBarExtent() if self.needsScrolling() else 0
        self.setFixedHeight(self.gridSize().height() + 2 * self.frameWidth() + scrollBar)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fitThumbnails()
        self.reportView()  # more or less of the row may show, at the same size

    def scrollToRow(self, row: int) -> None:
        """Put `row` at the start of the strip: now if it is shown, else once it is.

        A hidden strip (its tab not in front) does not lay its rows out, so a
        scroll worked out then lands part-way into an image.
        """
        if 0 <= row < self.count():
            self.pendingRow = row
            self.applyPendingRow()
            self.reportView()

    def applyPendingRow(self) -> None:
        if self.pendingRow is None or not self.isVisible():
            return
        self.executeDelayedItemsLayout()  # the scroll range must fit these rows first
        row, self.pendingRow = self.pendingRow, None
        self.alongScrollBar().setValue(row * self.cellStep())

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.applyPendingRow()

    def rowsInView(self) -> tuple[int, int] | None:
        """The rows in view now, (first, last); None with nothing to show."""
        if self.pendingRow is not None:
            return self.pendingRow, self.pendingRow  # in view as soon as it is shown
        if self.tile.isEmpty():
            return None
        return rowsInView(self.alongScrollBar().value(), self.cellStep(),
                          self.availableLength(), self.count(), self.isVertical())

    def reportView(self, *_args: object) -> None:
        viewed = self.rowsInView()
        if viewed is not None and viewed != self.viewed:
            self.viewed = viewed
            self.viewChanged.emit(*viewed)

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
