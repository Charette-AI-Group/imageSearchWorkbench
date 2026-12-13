"""Tests for the film strip: the full-width feed, the count-sized row, and reading on demand."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QAbstractSlider, QListView, QStyle

from imageSearchWorkbench.ui.widgets.filmStrip import (
    FilmStrip,
    cellPadding,
    feedTileSize,
    fitTile,
    rowsInView,
    snappedStep,
    thumbnailSize,
)

minimum, maximum = 80, 192
vertical, horizontal = Qt.Orientation.Vertical, Qt.Orientation.Horizontal


def picture(width: int = 30, height: int = 30, colour: str = "red") -> QImage:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def makeStrip(qtbot, count: int, size: tuple[int, int] = (900, 600),
              orientation: Qt.Orientation = vertical, budgetPixels: int | None = None) -> FilmStrip:
    extra = {} if budgetPixels is None else {"budgetPixels": budgetPixels}
    strip = FilmStrip(minimum, maximum, orientation, **extra)
    qtbot.addWidget(strip)
    strip.resize(*size)
    strip.show()
    strip.setImages([Path(f"C:/photos/{number}.jpg") for number in range(count)])
    return strip


def wantedRequests(strip: FilmStrip) -> list[tuple[list[int], int, int]]:
    requests: list = []
    strip.thumbnailsWanted.connect(
        lambda rows, width, height: requests.append((rows, width, height))
    )
    return requests


def scrollToEnd(qtbot, strip: FilmStrip) -> None:
    """Once Qt has laid the list out, which is when the scroll range is known."""
    bar = strip.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0, timeout=2000)
    bar.setValue(bar.maximum())


def showsPlaceholder(strip: FilmStrip, row: int) -> bool:
    return strip.item(row).icon().pixmap(16).toImage() == strip.placeholder.pixmap(16).toImage()


# -------------------------------------------------------------- sizing --


def testFewImagesInARowShowLargeCappedAtTheMaximum() -> None:
    assert thumbnailSize(2, 1000, minimum, maximum) == maximum


def testMoreImagesInARowShareTheLength() -> None:
    assert thumbnailSize(8, 1000, minimum, maximum) == 1000 // 8 - cellPadding


def testRowThumbnailsNeverShrinkBelowTheMinimum() -> None:
    assert thumbnailSize(500, 1000, minimum, maximum) == minimum


def testAFeedFrameIsAsWideAsTheStripAndFourByThree() -> None:
    assert feedTileSize(812, 2000, 20, minimum) == QSize(800, 600)


def testAFeedFrameIsNeverTallerThanTheStripCanShow() -> None:
    """A whole picture with its name always fits on screen."""
    assert feedTileSize(812, 400, 20, minimum) == QSize(800, 400 - 20 - cellPadding)


def testAPictureIsCentredOnAClearFrame() -> None:
    tile = fitTile(picture(30, 60), 100, 60).toImage()
    assert tile.size().toTuple() == (100, 60)
    assert tile.pixelColor(0, 0).alpha() == 0  # the padding is clear, not a border
    assert tile.pixelColor(50, 30) == QColor("red")


# --------------------------------------------------------------- feed --


def testTheStripRunsVerticallyByDefault(qtbot) -> None:
    strip = FilmStrip(minimum, maximum)
    qtbot.addWidget(strip)
    assert strip.isVertical()
    assert strip.flow() == QListView.Flow.TopToBottom


def testEveryImageInTheFeedIsAsWideAsTheStrip(qtbot) -> None:
    one, many = makeStrip(qtbot, 1), makeStrip(qtbot, 40)
    frame = 2 * one.frameWidth()
    assert one.tileSize().width() == 900 - frame - cellPadding
    # Many images do not make them smaller: the feed scrolls instead, giving up
    # only the width its scroll bar takes.
    extent = many.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
    assert many.tileSize().width() == 900 - frame - extent - cellPadding
    qtbot.waitUntil(lambda: many.verticalScrollBar().isVisible(), timeout=2000)


def testASingleImageNeedsNoScrolling(qtbot) -> None:
    assert not makeStrip(qtbot, 1).needsScrolling()


def testWideningTheStripWidensItsImages(qtbot) -> None:
    strip = makeStrip(qtbot, 3, size=(600, 600))
    before = strip.tileSize().width()

    strip.resize(1000, 600)

    qtbot.waitUntil(lambda: strip.tileSize().width() > before, timeout=2000)


# ---------------------------------------------------------------- row --


def testARowsThumbnailsShrinkAsImagesAreAdded(qtbot) -> None:
    few = makeStrip(qtbot, 2, size=(1000, 300), orientation=horizontal)
    many = makeStrip(qtbot, 6, size=(1000, 300), orientation=horizontal)
    assert few.thumbnailEdge() > many.thumbnailEdge()
    assert few.height() > many.height()  # as tall as its thumbnails


def testACrowdedRowScrollsAtTheMinimum(qtbot) -> None:
    row = makeStrip(qtbot, 60, size=(1000, 300), orientation=horizontal)
    assert row.thumbnailEdge() == minimum and row.needsScrolling()
    qtbot.waitUntil(lambda: row.horizontalScrollBar().isVisible(), timeout=2000)


# --------------------------------------------------- reading on demand --


def testOnlyTheImagesOnScreenAndAScreenAheadAreAskedFor(qtbot) -> None:
    strip = makeStrip(qtbot, 40)
    requests = wantedRequests(strip)

    strip.requestVisibleThumbnails()

    rows, width, height = requests[-1]
    visible = strip.visibleRows()
    assert rows[: len(visible)] == list(visible)  # what is on screen comes first
    assert len(rows) <= 2 * len(visible) + 1  # plus a screenful ahead, not all 40
    assert QSize(width, height) == strip.tileSize()


def testScrollingAsksForTheNewlyShownImages(qtbot) -> None:
    strip = makeStrip(qtbot, 40)
    requests = wantedRequests(strip)

    scrollToEnd(qtbot, strip)

    assert requests and 39 in requests[-1][0]


def testALoadedImageIsNotAskedForAgain(qtbot) -> None:
    strip = makeStrip(qtbot, 3)
    tile = strip.tileSize()
    strip.setThumbnail(0, tile.width(), tile.height(), picture())
    requests = wantedRequests(strip)

    strip.requestVisibleThumbnails()

    assert 0 not in requests[-1][0]


def testAPictureReadForAnOldSizeIsDropped(qtbot) -> None:
    """The strip was resized meanwhile; a fresh request at the new size is on its way."""
    strip = makeStrip(qtbot, 2)

    strip.setThumbnail(0, 10, 10, picture())

    assert showsPlaceholder(strip, 0)
    assert 0 not in strip.loaded


def testAnUnreadablePictureKeepsThePlaceholderAndIsNotAskedAgain(qtbot) -> None:
    strip = makeStrip(qtbot, 2)
    tile = strip.tileSize()

    strip.setThumbnail(1, tile.width(), tile.height(), QImage())

    assert showsPlaceholder(strip, 1)
    assert strip.loaded[1] == tile


def testFarAwayPicturesAreLetGoToBoundMemory(qtbot) -> None:
    """A tiny budget: only the rows around the screen keep their pictures."""
    strip = makeStrip(qtbot, 40, budgetPixels=1)
    tile = strip.tileSize()
    for row in range(40):
        strip.setThumbnail(row, tile.width(), tile.height(), picture())

    scrollToEnd(qtbot, strip)

    assert 0 not in strip.loaded and 39 in strip.loaded
    assert showsPlaceholder(strip, 0)


# ---------------------------------------------------------- stepping --


def testAStepForwardGoesToTheStartOfTheNextImage() -> None:
    assert snappedStep(0, 500, 1, True, 10_000) == 500
    assert snappedStep(730, 500, 1, True, 10_000) == 1000  # from part-way into one


def testAStepBackFromPartWayGoesToThatImagesStartFirst() -> None:
    assert snappedStep(730, 500, 1, False, 10_000) == 500
    assert snappedStep(500, 500, 1, False, 10_000) == 0
    assert snappedStep(0, 500, 1, False, 10_000) == 0


def testAPageStepsOverEveryWholeImageOnScreen() -> None:
    """Three images on screen: a page shows the next three, starting with the first not shown."""
    assert snappedStep(400, 200, 3, True, 10_000) == 1000
    assert snappedStep(500, 200, 3, True, 10_000) == 1000  # part-way into the image at 400
    assert snappedStep(1000, 200, 3, False, 10_000) == 400


def testAStepStopsAtTheEndOfTheScrollRange() -> None:
    """The last image starts past where the strip can scroll to; the end is as far as it goes."""
    assert snappedStep(9800, 500, 1, True, 9900) == 9900
    assert snappedStep(9900, 500, 1, False, 9900) == 9500


def scrollBarReady(qtbot, strip: FilmStrip):
    bar = strip.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0, timeout=2000)
    return bar


def testTheScrollBarArrowsMoveOneWholeImage(qtbot) -> None:
    strip = makeStrip(qtbot, 40)
    bar, step = scrollBarReady(qtbot, strip), strip.gridSize().height()

    bar.triggerAction(QAbstractSlider.SliderAction.SliderSingleStepAdd)
    assert bar.value() == step
    bar.triggerAction(QAbstractSlider.SliderAction.SliderSingleStepAdd)
    assert bar.value() == 2 * step
    bar.triggerAction(QAbstractSlider.SliderAction.SliderSingleStepSub)
    assert bar.value() == step


def testThePageClicksLandOnTheStartOfAnImage(qtbot) -> None:
    strip = makeStrip(qtbot, 40)
    bar, step = scrollBarReady(qtbot, strip), strip.gridSize().height()
    bar.setValue(step // 3)  # scrolled part-way by the wheel

    bar.triggerAction(QAbstractSlider.SliderAction.SliderPageStepAdd)
    assert bar.value() % step == 0 and bar.value() > step // 3
    bar.triggerAction(QAbstractSlider.SliderAction.SliderPageStepSub)
    assert bar.value() == 0


def testTheWheelAndTheSliderStillScrollSmoothly(qtbot) -> None:
    strip = makeStrip(qtbot, 40)
    bar = scrollBarReady(qtbot, strip)

    bar.setSliderPosition(37)  # what dragging the slider does
    bar.triggerAction(QAbstractSlider.SliderAction.SliderMove)

    assert bar.value() == 37


def testARowsArrowsMoveOneThumbnail(qtbot) -> None:
    row = makeStrip(qtbot, 60, size=(1000, 300), orientation=horizontal)
    bar = row.horizontalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0, timeout=2000)

    bar.triggerAction(QAbstractSlider.SliderAction.SliderSingleStepAdd)

    assert bar.value() == row.gridSize().width()


# -------------------------------------------------------------- items --


def testEachImageIsNamedAndShowsItsPath(qtbot) -> None:
    strip = makeStrip(qtbot, 1)
    assert strip.item(0).text() == "0.jpg"
    assert strip.item(0).toolTip() == str(Path("C:/photos/0.jpg"))
    assert strip.images() == [Path("C:/photos/0.jpg")]


def testActivatingAnImageReportsItsPath(qtbot) -> None:
    strip = makeStrip(qtbot, 3)
    with qtbot.waitSignal(strip.imageActivated) as activated:
        strip.itemActivated.emit(strip.item(1))
    assert activated.args == [Path("C:/photos/1.jpg")]



# ------------------------------------------------------------ in view --


def testAFeedNamesTheOneImageMostOnScreen() -> None:
    assert rowsInView(0, 100, 100, 10, single=True) == (0, 0)
    assert rowsInView(240, 100, 100, 10, single=True) == (2, 2)  # 60 of row 2, 40 of row 3
    assert rowsInView(260, 100, 100, 10, single=True) == (3, 3)  # 40 of row 2, 60 of row 3


def testAFeedHalfWayBetweenTwoNamesTheFirst() -> None:
    assert rowsInView(250, 100, 100, 10, single=True) == (2, 2)


def testARowNamesEveryImageAtLeastHalfOnScreen() -> None:
    # 100 px cells, 450 px showing from 30: rows 0 (70 shown) to 4 (80 shown) count.
    assert rowsInView(30, 100, 450, 10, single=False) == (0, 4)
    # From 60: row 0 shows 40, less than half; row 5 shows 10.
    assert rowsInView(60, 100, 450, 10, single=False) == (1, 4)


def testAShortRowNamesAllItsImages() -> None:
    assert rowsInView(0, 100, 900, 5, single=False) == (0, 4)


def testNothingToShowIsNothingInView() -> None:
    assert rowsInView(0, 100, 100, 0, single=True) is None
    assert rowsInView(0, 0, 100, 5, single=True) is None
