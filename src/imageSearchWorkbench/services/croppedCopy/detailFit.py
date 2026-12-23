"""The second look: is a picture really cut from an image? Its fine detail says so.

The first look (toneFit.py) goes by light and dark areas, which unrelated
pictures can share. Edges and textures they do not. So each image is made
128 px, twice as large, and only its fine detail is kept: the difference
between a slight blur, which takes the grain off, and a strong one, which holds
the light and dark areas. The picture gets the same, and is slid over it at
many sizes; the fit is again the normalised cross-correlation.

Measured on 136 real scans against 30,436 photographs: the 29 whose original
was among them fit it at 0.93 to 0.99, and no scan fits any other photograph
at more than 0.82. So the fit in percent serves as how alike they are, on the
slider's own scale, and its 90 % falls in the gap.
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

detailEdge = 128  # px, the longest side of the images compared
# Closer steps than the first look's: detail only fits when it lies within a pixel or so.
scales = np.arange(1.0, smallestScale - 0.01, -0.02).tolist()
slightBlur, strongBlur = 1.0, 4.0  # px, the standard deviations
# Grey levels. An area with less detail than this is blank, and has nothing to agree on.
minDetail = 0.03


def blurred(levels: np.ndarray, deviation: float) -> np.ndarray:
    """A Gaussian blur of a height x width array, its edges continued outwards."""
    reach = int(3 * deviation) + 1
    weights = np.exp(-np.arange(-reach, reach + 1) ** 2 / (2 * deviation**2))
    weights /= weights.sum()
    for axis in (0, 1):
        padding = [(0, 0), (0, 0)]
        padding[axis] = (reach, reach)
        padded = np.pad(levels, padding, mode="edge")
        windows = np.lib.stride_tricks.sliding_window_view(padded, len(weights), axis=axis)
        levels = windows @ weights
    return levels


def detailOf(levels: np.ndarray) -> np.ndarray:
    levels = levels.astype(np.float64)
    return blurred(levels, slightBlur) - blurred(levels, strongBlur)


def runningSums(images: np.ndarray) -> np.ndarray:
    """Sums of all above and to the left, from which any box's sum takes four look-ups."""
    return np.pad(images, ((0, 0), (1, 0), (1, 0))).cumsum(axis=1).cumsum(axis=2)


def boxSums(sums: np.ndarray, height: int, width: int) -> np.ndarray:
    """The sum of the height x width box at every position, of each image."""
    return (sums[:, height:, width:] - sums[:, :-height, width:]
            - sums[:, height:, :-width] + sums[:, :-height, :-width])


def fitsInside(picture: QImage, details: np.ndarray,
               shouldStop: Callable[[], bool]) -> np.ndarray | None:
    """The best fit of `picture`, this way up, in each of `details`: count x height x width.

    Sliding is a product of Fourier transforms. They wrap round, but no position
    that keeps the picture inside the image reaches the edge, so nothing is lost.
    """
    count, height, width = details.shape
    waves = np.fft.rfft2(details)
    sums, squares = runningSums(details), runningSums(details**2)
    best = np.full(count, -1.0)
    for scale in scales:
        if shouldStop():
            return None
        size = placedSize(picture, width, height, scale)
        if size is None:
            continue
        w, h = size
        patch = detailOf(greyAt(picture, size))
        patch -= patch.mean()
        patch /= np.linalg.norm(patch) + 1e-6
        products = np.fft.irfft2(waves * np.conj(np.fft.rfft2(patch, (height, width))),
                                 (height, width))[:, :height - h + 1, :width - w + 1]
        variation = boxSums(squares, h, w) - boxSums(sums, h, w) ** 2 / (h * w)
        spread = np.sqrt(np.maximum(variation, minDetail**2 * h * w))
        best = np.maximum(best, (products / spread).max(axis=(1, 2)))
    return best


def wholeFits(picture: QImage, images: Sequence[np.ndarray]) -> np.ndarray:
    """How well all of `picture` fits all of each image, for those of its shape; else -1.

    Sliding leaves out the picture's edges, as a scan's may show the paper, and tries only
    so many sizes, so an exact copy came out at 92 to 99 %. Laid whole over it, it is 100 %.
    """
    fits = np.full(len(images), -1.0)
    for (height, width), places in bySize(images).items():
        fit = min(width / picture.width(), height / picture.height())
        if (abs(picture.width() * fit - width) > 1 or abs(picture.height() * fit - height) > 1):
            continue
        patch = detailOf(greyAt(picture, (width, height)))
        patch -= patch.mean()
        patch /= np.linalg.norm(patch) + 1e-6
        for place in places:
            detail = detailOf(images[place])
            spread = max(detail.std(), minDetail) * np.sqrt(detail.size)
            fits[place] = (detail * patch).sum() / spread
    return fits


def fitsAmong(picture: QImage, images: Sequence[np.ndarray],
              shouldStop: Callable[[], bool]) -> np.ndarray | None:
    """The best fit of `picture` in each image: grey levels at detailEdge; None if stopped."""
    fits = np.full(len(images), -1.0)
    for places in bySize(images).values():
        details = np.stack([detailOf(images[place]) for place in places])
        for version in waysUp(picture, details.shape[2], details.shape[1]):
            found = fitsInside(version, details, shouldStop)
            if found is None:
                return None
            fits[places] = np.maximum(fits[places], found)
    return fits
