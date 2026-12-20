"""Tests for the perceptual hash: copies share it, other pictures do not."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from searchFixtures import makePicture, saveCopy

from imageSearchWorkbench.services.duplicates.perceptualHash import hashImage, hashOfQImage


def bitsApart(first: int, second: int) -> int:
    return (first ^ second).bit_count()


def colourApart(first: int, second: int) -> int:
    return max(abs(((first >> shift) & 255) - ((second >> shift) & 255)) for shift in (0, 8, 16))


def testCopiesResizedOrSavedAgainShareTheHash(qapp, tmp_path) -> None:
    original = makePicture(tmp_path / "original.jpg", seed=1, size=(640, 480))
    copies = [saveCopy(original, tmp_path / "half.jpg", scale=0.5, quality=60),
              saveCopy(original, tmp_path / "copy.png"),
              saveCopy(original, tmp_path / "tiny.jpg", scale=0.2, quality=80)]
    first = hashImage(original)
    for copy in copies:
        other = hashImage(copy)
        assert bitsApart(first.shape, other.shape) <= 2, copy.name
        assert colourApart(first.colour, other.colour) <= 4, copy.name


def testDifferentPicturesHaveDifferentHashes(qapp, tmp_path) -> None:
    hashes = [hashImage(makePicture(tmp_path / f"{seed}.jpg", seed)) for seed in range(6)]
    for index, first in enumerate(hashes):
        for second in hashes[index + 1:]:
            assert bitsApart(first.shape, second.shape) > 10


def testAPlainPictureHashesTheSameAtAnySizeButKeepsItsColour(qapp) -> None:
    """Its patterns are all rounding noise, which would set its bits at random."""
    def plain(colour: str, width: int, height: int) -> QImage:
        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(QColor(colour))
        return image

    blue, bigBlue, red = (hashOfQImage(plain("#0070d0", 64, 48)),
                          hashOfQImage(plain("#0070d0", 1920, 1200)),
                          hashOfQImage(plain("#d00000", 640, 480)))
    assert blue == bigBlue
    assert blue.shape == red.shape
    assert blue.colour == 0x0070D0 and red.colour == 0xD00000


def testTransparencyCountsAsWhite(qapp) -> None:
    def square(background: QColor) -> QImage:
        image = QImage(100, 100, QImage.Format.Format_ARGB32)
        image.fill(background)
        painter = QPainter(image)
        painter.fillRect(20, 30, 40, 50, Qt.GlobalColor.black)
        painter.end()
        return image

    assert hashOfQImage(square(QColor(0, 0, 0, 0))) == hashOfQImage(square(QColor("white")))


def testAFileThatIsNotAPictureHasNoHash(qapp, tmp_path) -> None:
    broken = tmp_path / "broken.jpg"
    broken.write_text("not a picture", encoding="utf-8")
    assert hashImage(broken) is None
    assert hashImage(tmp_path / "missing.jpg") is None
