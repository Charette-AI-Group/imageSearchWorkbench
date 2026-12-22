"""A picture's perceptual hash: 64 bits of its shapes that copies share, and its colour.

A copy resized, saved again at another quality, or turned by its camera's
orientation tag still gives nearly the same bits, while a different picture
gives about half of them different. So how many bits two hashes share says
how alike the pictures are, without reading either picture again.

The bits are worked out from grey, so they miss colour: a blue card and a
red one with the same number on it share them all. So the picture's average
colour is kept beside them, which a copy keeps too.

The picture is read small (JPEG decodes at a fraction of the cost that way),
made grey, and squeezed to 32 x 32. A discrete cosine transform of that grid
gives its patterns from the coarsest to the finest; the 8 x 8 coarsest are
what a copy keeps, and each bit says whether one of them is above their
median. Reading uses QImage, which may run on any thread, so many pictures
are hashed at once.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

logger = logging.getLogger(__name__)

hashBits = 64
gridSide = 32  # the picture is squeezed to this before the transform
keptSide = 8  # the coarsest keptSide x keptSide patterns make the hash
readEdge = 256  # px, the longest side read; plenty for a 32 x 32 grid
patternDecimals = 2  # grey levels run 0..255, so this is far below any real pattern


@dataclass(frozen=True)
class PictureHash:
    shape: int  # hashBits bits
    colour: int  # the average colour, 0xRRGGBB


def cosineMatrix(size: int) -> np.ndarray:
    """The orthonormal DCT-II matrix: row k is the k-th pattern, coarsest first."""
    k = np.arange(size)[:, None]
    i = np.arange(size)[None, :]
    matrix = np.cos(np.pi * (2 * i + 1) * k / (2 * size)) * np.sqrt(2.0 / size)
    matrix[0] /= np.sqrt(2.0)
    return matrix.astype(np.float32)


transform = cosineMatrix(gridSide)


def readSmall(path: Path) -> QImage:
    """The picture upright, its longest side at most readEdge; a null QImage if unreadable."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > readEdge:
        reader.setScaledSize(size.scaled(QSize(readEdge, readEdge),
                                         Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        logger.info("Cannot hash %s: %s", path, reader.errorString())
    return image


def onWhite(image: QImage) -> QImage:
    """`image` opaque, on white where it was transparent."""
    if not image.hasAlphaChannel():
        return image
    flat = QImage(image.size(), QImage.Format.Format_RGB32)
    flat.fill(Qt.GlobalColor.white)
    painter = QPainter(flat)
    painter.drawImage(0, 0, image)
    painter.end()
    return flat


def colourGrid(image: QImage) -> QImage:
    """`image` squeezed to gridSide x gridSide, opaque, transparency on white."""
    grid = onWhite(image).scaled(gridSide, gridSide, Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)
    return grid.convertToFormat(QImage.Format.Format_RGB888)


def pixels(grid: QImage, channels: int) -> np.ndarray:
    """The rows of `grid` as a gridSide x gridSide x channels array, the line padding cut."""
    rows = np.frombuffer(grid.constBits(), dtype=np.uint8, count=grid.sizeInBytes())
    rows = rows.reshape(gridSide, grid.bytesPerLine())[:, :gridSide * channels]
    return rows.reshape(gridSide, gridSide, channels)


def averageColour(grid: QImage) -> int:
    red, green, blue = np.round(pixels(grid, 3).reshape(-1, 3).mean(axis=0)).astype(int)
    return (int(red) << 16) | (int(green) << 8) | int(blue)


def greyLevels(grid: QImage) -> np.ndarray:
    grey = grid.convertToFormat(QImage.Format.Format_Grayscale8)
    return pixels(grey, 1)[:, :, 0].astype(np.float32)


def hashOfGrid(grid: np.ndarray) -> int:
    patterns = (transform @ grid @ transform.T)[:keptSide, :keptSide].ravel()
    # A plain picture has no patterns, only rounding noise, which would set its
    # bits at random: rounded away, every plain picture hashes the same.
    patterns = np.round(patterns, patternDecimals)
    # The first is the picture's overall brightness, which says nothing of its shapes.
    bits = patterns > np.median(patterns[1:])
    return int.from_bytes(np.packbits(bits).tobytes(), "big")


def hashImage(path: Path) -> PictureHash | None:
    """The perceptual hash of the picture at `path`; None if it cannot be read as one."""
    image = readSmall(path)
    if image.isNull():
        return None
    return hashOfQImage(image)


def hashOfQImage(image: QImage) -> PictureHash:
    """The hash of a picture already in memory."""
    grid = colourGrid(image)
    return PictureHash(hashOfGrid(greyLevels(grid)), averageColour(grid))
