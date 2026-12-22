"""Laying a picture inside an image: at which sizes, which way up, and as grey levels.

The first look (toneFit.py) and the second (detailFit.py) both slide the
picture chosen over images made small. Here is what they share. An image's
size is always given with its longest side at an `edge` in px.

QImage, not a widget, so this runs on any thread.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QTransform

from imageSearchWorkbench.services.duplicates.perceptualHash import onWhite

borderCut = 0.015  # of each side of the picture: a scan's edge shows the paper or the glass
smallestScale = 0.56  # of the largest size that fits the image; a tighter crop is not tried
# The least of the image's square, edge x edge, that the picture may cover. Smaller, it is so
# few pixels that it fits somewhere by chance: an upright print laid in a wide panorama scored
# 0.95 by tone, and a wide one in a tall photograph 0.85 by detail, at 5 %. True ones start at 23 %.
minShare = 0.1


def greyArray(image: QImage) -> np.ndarray:
    """The grey levels, height x width, 0..255; transparency on white."""
    grey = onWhite(image).convertToFormat(QImage.Format.Format_Grayscale8)
    rows = np.frombuffer(grey.constBits(), dtype=np.uint8, count=grey.sizeInBytes())
    return rows.reshape(grey.height(), grey.bytesPerLine())[:, :grey.width()].copy()


def fitted(image: QImage, edge: int) -> QImage:
    """`image` with its longest side at `edge` px."""
    return image.scaled(QSize(edge, edge), Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)


def withoutBorder(picture: QImage) -> QImage:
    left, top = round(picture.width() * borderCut), round(picture.height() * borderCut)
    return picture.copy(left, top, picture.width() - 2 * left, picture.height() - 2 * top)


def waysUp(picture: QImage, width: int, height: int) -> list[QImage]:
    """The picture, and turned a quarter either way too if it lies across an image this size.

    A print is often scanned sideways; one upside down is not looked for.
    """
    if (picture.width() >= picture.height()) == (width >= height):
        return [picture]
    return [picture, *(picture.transformed(QTransform().rotate(angle)) for angle in (90, 270))]


def placedSize(picture: QImage, width: int, height: int, scale: float) -> tuple[int, int] | None:
    """(width, height) of the picture at `scale` of the largest that fits; None if too small."""
    fit = min(width / picture.width(), height / picture.height()) * scale
    placed = (min(width, max(1, round(picture.width() * fit))),
              min(height, max(1, round(picture.height() * fit))))
    enough = minShare * max(width, height) ** 2
    return placed if placed[0] * placed[1] >= enough else None


def greyAt(picture: QImage, size: tuple[int, int]) -> np.ndarray:
    small = picture.scaled(*size, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    return greyArray(small)


def bySize(images: Sequence[np.ndarray]) -> dict[tuple[int, int], list[int]]:
    """Where the images of each (height, width) are in `images`, as those are compared together."""
    places: dict[tuple[int, int], list[int]] = {}
    for index, image in enumerate(images):
        places.setdefault(image.shape, []).append(index)
    return places
