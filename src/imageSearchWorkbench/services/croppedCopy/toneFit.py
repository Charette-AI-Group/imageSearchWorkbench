"""The first look: which images could a picture have been cut from, by their light and dark.

A print is usually a crop of the photograph - its edges are cut to the
paper's shape - and its colours have shifted. A perceptual hash describes the
whole frame, so a crop changes it all. Here the picture is laid over each
image at several sizes and every position, and the best fit counts: the
normalised cross-correlation of the grey levels, 1 for the same picture
whatever its brightness and contrast, and near 0 for an unrelated one.

At this size only the tones are left, and some pictures that have nothing to
do with each other share them: on 104 old prints with no original among
30,436 photographs, the best fits ran up to 0.96, while true originals start
at 0.87. So this only says which images deserve the second look (detailFit.py).

Images of the same small size are compared together: the picture, laid at
every position on an empty frame, makes the rows of one matrix, the images
make another, and their product is every fit at once.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
from PySide6.QtGui import QImage

from imageSearchWorkbench.services.croppedCopy.placing import (
    bySize,
    greyAt,
    placedSize,
    smallestScale,
    waysUp,
)

thumbnailEdge = 64  # px, the longest side of the thumbnails kept; half that for the first pass
kept = 60  # how many images of the first pass, at half size, are compared at full size
scales = (1.0, 0.92, 0.85, 0.78, 0.7, 0.63, smallestScale)
# Grey levels. A patch with less contrast is blank sky or wall: it would fit anything.
minContrast = 6.0
imagesAtOnce = 4096


def placements(patch: np.ndarray, height: int, width: int) -> tuple[np.ndarray, np.ndarray]:
    """The patch, of mean 0 and length 1, and a mask of where it lies, at every position.

    Two arrays of positions x (height * width).
    """
    grey = patch.astype(np.float32)
    grey -= grey.mean()
    grey /= np.linalg.norm(grey) + 1e-6
    h, w = patch.shape
    tops, lefts = height - h + 1, width - w + 1
    laid = np.zeros((2, tops, lefts, height, width), dtype=np.float32)
    for top in range(tops):
        for left in range(lefts):
            laid[0, top, left, top:top + h, left:left + w] = grey
            laid[1, top, left, top:top + h, left:left + w] = 1
    shapes, masks = laid.reshape(2, tops * lefts, height * width)
    return shapes, masks


def fitsInside(picture: QImage, images: np.ndarray,
               shouldStop: Callable[[], bool]) -> np.ndarray | None:
    """The best fit of `picture`, this way up, in each of `images`: count x height x width."""
    count, height, width = images.shape
    best = np.full(count, -1.0, dtype=np.float32)
    for scale in scales:
        size = placedSize(picture, width, height, scale)
        if size is None:
            continue
        area = size[0] * size[1]
        shapes, masks = placements(greyAt(picture, size), height, width)
        for start in range(0, count, imagesAtOnce):
            if shouldStop():
                return None
            block = images[start:start + imagesAtOnce].reshape(-1, height * width)
            block = block.astype(np.float32)
            sums = block @ masks.T
            variation = (block * block) @ masks.T - sums * sums / area
            spread = np.sqrt(np.maximum(variation, 1e-6))
            fits = (block @ shapes.T) / spread
            fits[spread <= minContrast * np.sqrt(area)] = -1
            best[start:start + imagesAtOnce] = np.maximum(
                best[start:start + imagesAtOnce], fits.max(axis=1))
    return best


def halved(images: np.ndarray) -> np.ndarray:
    """Thumbnails, count x height x width, at half their size, each pixel the mean of four."""
    _count, height, width = images.shape
    even = np.pad(images, ((0, 0), (0, height % 2), (0, width % 2)), mode="edge")
    total = (even[:, ::2, ::2].astype(np.uint16) + even[:, 1::2, ::2]
             + even[:, ::2, 1::2] + even[:, 1::2, 1::2])
    return (total / 4).astype(np.float32)


def fitsAmong(picture: QImage, thumbnails: Sequence[np.ndarray], shouldStop: Callable[[], bool],
              atHalfSize: bool = False) -> np.ndarray | None:
    """The best fit of `picture` in each thumbnail, whatever their sizes; None if stopped."""
    fits = np.full(len(thumbnails), -1.0, dtype=np.float32)
    for places in bySize(thumbnails).values():
        images = np.stack([thumbnails[place] for place in places])
        if atHalfSize:
            images = halved(images)
        for version in waysUp(picture, images.shape[2], images.shape[1]):
            found = fitsInside(version, images, shouldStop)
            if found is None:
                return None
            fits[places] = np.maximum(fits[places], found)
    return fits


def bestFits(picture: QImage, thumbnails: Sequence[np.ndarray], count: int,
             shouldStop: Callable[[], bool]) -> list[int] | None:
    """Where the `count` thumbnails `picture` fits best are, the best first; None if stopped."""
    first = fitsAmong(picture, thumbnails, shouldStop, atHalfSize=True)
    if first is None:
        return None
    places = np.argsort(-first, kind="stable")[:max(kept, count)].tolist()
    second = fitsAmong(picture, [thumbnails[place] for place in places], shouldStop)
    if second is None:
        return None
    return [places[index] for index in np.argsort(-second, kind="stable")[:count].tolist()]
