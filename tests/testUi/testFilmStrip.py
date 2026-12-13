"""Tests for the film strip and its sizing."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QListView, QStyle

from imagesSearchTool.ui.widgets.filmStrip import (
    FilmStrip,
    cellPadding,
    squareTile,
    thumbnailSize,
)

minimum, maximum = 80, 192


def testFewImagesShowLargeCappedAtTheMaximum() -> None:
    assert thumbnailSize(1, 1000, minimum, maximum) == maximum
    assert thumbnailSize(2, 1000, minimum, maximum) == maximum


def testMoreImagesShareTheLength() -> None:
    assert thumbnailSize(8, 1000, minimum, maximum) == 1000 // 8 - cellPadding


def testAVerticalCellAlsoMakesRoomForTheName() -> None:
    """The name sits under the picture, so down a column it takes length too."""
    assert thumbnailSize(8, 1000, minimum, maximum, overhead=30) == 1000 // 8 - 30


def testThumbnailsNeverShrinkBelowTheMinimum() -> None:
    assert thumbnailSize(500, 1000, minimum, maximum) == minimum


vertical, horizontal = Qt.Orientation.Vertical, Qt.Orientation.Horizontal
bothWays = pytest.mark.parametrize(
    "orientation", [vertical, horizontal], ids=["vertical", "horizontal"]
)


def makeStrip(qtbot, count: int, length: int = 1000,
              orientation: Qt.Orientation = vertical) -> FilmStrip:
    """A strip `length` px long in its own direction."""
    strip = FilmStrip(minimum, maximum, orientation)
    qtbot.addWidget(strip)
    strip.resize(*((300, length) if orientation == vertical else (length, 300)))
    strip.show()
    strip.setImages([Path(f"C:/photos/{number}.jpg") for number in range(count)])
    return strip


def thickness(strip: FilmStrip) -> int:
    return strip.width() if strip.isVertical() else strip.height()


def alongScrollBar(strip: FilmStrip):
    return strip.verticalScrollBar() if strip.isVertical() else strip.horizontalScrollBar()


def testTheStripRunsVerticallyByDefault(qtbot) -> None:
    strip = FilmStrip(minimum, maximum)
    qtbot.addWidget(strip)
    assert strip.isVertical()
    assert strip.flow() == QListView.Flow.TopToBottom


@bothWays
def testTheThumbnailsShrinkAsImagesAreAdded(qtbot, orientation) -> None:
    few = makeStrip(qtbot, 2, orientation=orientation)
    many = makeStrip(qtbot, 6, orientation=orientation)
    assert few.thumbnailEdge() > many.thumbnailEdge()
    assert few.iconSize().width() == few.thumbnailEdge()


@bothWays
def testTheStripIsOnlyAsThickAsItsThumbnails(qtbot, orientation) -> None:
    few = makeStrip(qtbot, 2, orientation=orientation)
    many = makeStrip(qtbot, 6, orientation=orientation)
    assert thickness(few) > thickness(many)
    assert thickness(few) >= few.thumbnailEdge()


@bothWays
def testTheScrollBarAppearsOnlyOnceTheMinimumIsReached(qtbot, orientation) -> None:
    fits = makeStrip(qtbot, 6, orientation=orientation)
    assert not fits.needsScrolling()
    qtbot.waitUntil(lambda: not alongScrollBar(fits).isVisible(), timeout=2000)

    crowded = makeStrip(qtbot, 60, orientation=orientation)
    assert crowded.thumbnailEdge() == minimum
    assert crowded.needsScrolling()
    qtbot.waitUntil(lambda: alongScrollBar(crowded).isVisible(), timeout=2000)


def testAScrollingColumnMakesRoomForItsScrollBar(qtbot) -> None:
    """So the scroll bar never covers the pictures or their names."""
    fits, crowded = makeStrip(qtbot, 2), makeStrip(qtbot, 60)
    frame = 2 * fits.frameWidth()
    assert fits.width() == fits.gridSize().width() + frame
    extent = crowded.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
    assert crowded.width() == crowded.gridSize().width() + 2 * crowded.frameWidth() + extent


@bothWays
def testLengtheningTheStripRefitsTheThumbnails(qtbot, orientation) -> None:
    strip = makeStrip(qtbot, 6, length=600, orientation=orientation)
    before = strip.thumbnailEdge()

    strip.resize(*((strip.width(), 1200) if strip.isVertical() else (1200, strip.height())))

    qtbot.waitUntil(lambda: strip.thumbnailEdge() > before, timeout=2000)


def testAThumbnailReplacesThePlaceholder(qtbot) -> None:
    strip = makeStrip(qtbot, 2)
    placeholder = strip.item(0).icon().cacheKey()
    picture = QImage(30, 30, QImage.Format.Format_RGB32)
    picture.fill(QColor("red"))

    strip.setThumbnail(0, picture)
    strip.setThumbnail(1, QImage())  # unreadable: keeps the placeholder

    assert strip.item(0).icon().cacheKey() != placeholder
    assert strip.item(1).icon().pixmap(16).toImage() == strip.placeholder.pixmap(16).toImage()


def testEachImageIsNamedAndShowsItsPath(qtbot) -> None:
    strip = makeStrip(qtbot, 1)
    assert strip.item(0).text() == "0.jpg"
    assert strip.item(0).toolTip() == str(Path("C:/photos/0.jpg"))
    assert strip.images() == [Path("C:/photos/0.jpg")]


def testDoubleClickingAnImageReportsItsPath(qtbot) -> None:
    strip = makeStrip(qtbot, 3)
    with qtbot.waitSignal(strip.imageActivated) as activated:
        strip.itemActivated.emit(strip.item(1))
    assert activated.args == [Path("C:/photos/1.jpg")]


def testTallAndWidePicturesGetTheSameSquareSoTheNamesLineUp() -> None:
    tall = QImage(30, 60, QImage.Format.Format_RGB32)
    wide = QImage(60, 30, QImage.Format.Format_RGB32)
    for picture in (tall, wide):
        picture.fill(QColor("red"))

    tallTile, wideTile = squareTile(tall), squareTile(wide)

    assert tallTile.size().toTuple() == wideTile.size().toTuple() == (60, 60)
    corner = tallTile.toImage().pixelColor(0, 0)
    assert corner.alpha() == 0  # the padding is clear, not a coloured border
    assert tallTile.toImage().pixelColor(30, 30) == QColor("red")
