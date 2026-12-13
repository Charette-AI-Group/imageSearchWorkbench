"""Tests for the film strip and its sizing."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QImage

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


def testMoreImagesShareTheWidth() -> None:
    assert thumbnailSize(8, 1000, minimum, maximum) == 1000 // 8 - cellPadding


def testThumbnailsNeverShrinkBelowTheMinimum() -> None:
    assert thumbnailSize(500, 1000, minimum, maximum) == minimum


def makeStrip(qtbot, count: int, width: int = 1000) -> FilmStrip:
    strip = FilmStrip(minimum, maximum)
    qtbot.addWidget(strip)
    strip.resize(width, 200)
    strip.show()
    strip.setImages([Path(f"C:/photos/{number}.jpg") for number in range(count)])
    return strip


def testTheThumbnailsShrinkAsImagesAreAdded(qtbot) -> None:
    few, many = makeStrip(qtbot, 2), makeStrip(qtbot, 9)
    assert few.thumbnailEdge() > many.thumbnailEdge()
    assert few.iconSize().width() == few.thumbnailEdge()


def testTheStripIsOnlyAsTallAsItsThumbnails(qtbot) -> None:
    few, many = makeStrip(qtbot, 2), makeStrip(qtbot, 9)
    assert few.height() > many.height()
    assert few.height() >= few.thumbnailEdge()


def testTheScrollBarAppearsOnlyOnceTheMinimumIsReached(qtbot) -> None:
    fits = makeStrip(qtbot, 9)
    assert not fits.needsScrolling()
    qtbot.waitUntil(lambda: not fits.horizontalScrollBar().isVisible(), timeout=2000)

    crowded = makeStrip(qtbot, 60)
    assert crowded.thumbnailEdge() == minimum
    assert crowded.needsScrolling()
    qtbot.waitUntil(lambda: crowded.horizontalScrollBar().isVisible(), timeout=2000)


def testWideningTheWindowRefitsTheThumbnails(qtbot) -> None:
    strip = makeStrip(qtbot, 8, width=600)
    before = strip.thumbnailEdge()

    strip.resize(1200, 200)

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
