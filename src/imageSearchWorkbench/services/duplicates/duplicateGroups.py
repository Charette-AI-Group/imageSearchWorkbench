"""Grouping images that are copies of each other, from their hashes or AI vectors.

Every image is compared with every other, a block of rows at a time so the
memory used stays bounded. Then the images are taken in order: the first not
yet in a group starts one, and every image not yet in a group that is at least
as alike to it as asked for joins it. So each image in a group is a copy of the
group's first image - not merely of some other copy. Joining copies of copies
instead would chain: among numbered cards, 1234 is nearly 1235, which is
nearly 1236, and every card ends up in one group.

How alike is a percentage, 100 % for the same picture. For hashes it is the
share of the 64 bits two images have in common, and their average colours
must be close too. For AI vectors it is scaled from the cosine of the angle
between them, as the model puts copies and edited copies - cropped, or in
other colours - at 0.98 and up, other pictures in the same style at 0.97,
and pictures of one scene at about 0.9: so 90 % is a cosine of 0.98, and
50 %, at Loosely Alike, is 0.90. (Copies resized and saved again at a low
quality can fall to 0.9 too; Perceptual Hash finds those.)

Groups come out in the order of their first image, and the images within a
group in their own order, so the search's folder order carries through.

Like an Image compares one picture with every image instead (alikeByHash,
alikeByVector), and gives each a percentage on the same scale, so an image
it lists at 90 % would join that picture's group in Duplicates at 90 %.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from imageSearchWorkbench.services.duplicates.perceptualHash import hashBits

blockCells = 4_000_000  # pairs compared at once; about 32 MB for hashes
# How far apart a copy's average colour may be, per channel of 0..255. Saving
# again or resizing moves it a level or two; another picture's is usually far.
colourTolerance = 16
aiCosineSpan = 0.2  # of the cosine, from 0 % alike up to 100 %


def maxHashDistance(thresholdPercent: int) -> int:
    """How many of the 64 bits may differ, for images at least `thresholdPercent` alike."""
    return math.floor(hashBits * (100 - thresholdPercent) / 100 + 1e-9)


def minCosine(thresholdPercent: int) -> float:
    return 1 - (100 - thresholdPercent) / 100 * aiCosineSpan


def rowStep(count: int) -> int:
    return max(1, blockCells // max(1, count))


def channels(colours: np.ndarray) -> np.ndarray:
    """0xRRGGBB colours as rows of three channel levels."""
    colours = np.asarray(colours, dtype=np.int64)
    return np.stack([(colours >> 16) & 255, (colours >> 8) & 255, colours & 255],
                    axis=1).astype(np.int16)


def hashPairs(shapes: np.ndarray, colours: np.ndarray, thresholdPercent: int,
              shouldStop: Callable[[], bool] = lambda: False) -> list[np.ndarray] | None:
    """Pairs (i, j), i < j, at least this alike and close in colour; None if stopped."""
    shapes = np.asarray(shapes, dtype=np.uint64)
    levels = channels(colours)
    limit = maxHashDistance(thresholdPercent)
    step = rowStep(len(shapes))
    pairs: list[np.ndarray] = []
    for start in range(0, len(shapes), step):
        if shouldStop():
            return None
        block = slice(start, start + step)
        alike = np.bitwise_count(shapes[block, None] ^ shapes[None, :]) <= limit
        rows, columns = np.nonzero(alike)  # few, so the colours are checked for these only
        apart = np.abs(levels[rows + start] - levels[columns]).max(axis=1, initial=0)
        close = apart <= colourTolerance
        pairs.append(laterPairs(rows[close] + start, columns[close]))
    return pairs


def vectorPairs(vectors: np.ndarray, thresholdPercent: int,
                shouldStop: Callable[[], bool] = lambda: False) -> list[np.ndarray] | None:
    """Pairs (i, j), i < j, of unit vectors at least this alike; None if stopped."""
    vectors = np.asarray(vectors, dtype=np.float32)
    limit = minCosine(thresholdPercent) - 1e-6  # the same picture may come out at 0.9999
    step = rowStep(len(vectors))
    pairs: list[np.ndarray] = []
    for start in range(0, len(vectors), step):
        if shouldStop():
            return None
        rows, columns = np.nonzero(vectors[start:start + step] @ vectors.T >= limit)
        pairs.append(laterPairs(rows + start, columns))
    return pairs


def alikeByHash(shape: int, colour: int, shapes: np.ndarray, colours: np.ndarray) -> np.ndarray:
    """How alike each image is to one picture, in whole percent; -1 where its colour is apart.

    The share of the 64 bits in common, rounded down: an image at least
    `p` % alike is exactly one within maxHashDistance(p) bits.
    """
    shapes = np.asarray(shapes, dtype=np.uint64)
    distances = np.bitwise_count(shapes ^ np.uint64(shape)).astype(np.int64)
    percents = 100 - (distances * 100 + hashBits - 1) // hashBits  # 100 - ceil(100 d / 64)
    apart = np.abs(channels(colours) - channels([colour])).max(axis=1, initial=0)
    percents[apart > colourTolerance] = -1
    return percents


def alikeByVector(vector: np.ndarray, vectors: np.ndarray) -> np.ndarray:
    """How alike each unit vector is to `vector`, in whole percent, on minCosine's scale.

    Rounded to the nearest: kept as float16, the same picture comes out a hair under 1.
    """
    cosines = np.asarray(vectors, dtype=np.float32) @ np.asarray(vector, dtype=np.float32)
    percents = np.floor(100 - (1 - cosines) * 100 / aiCosineSpan + 0.5)
    return np.clip(percents, 0, 100).astype(np.int64)


def laterPairs(rows: np.ndarray, columns: np.ndarray) -> np.ndarray:
    later = columns > rows
    return np.stack([rows[later], columns[later]], axis=1)


def groupsOf(count: int, pairs: list[np.ndarray]) -> list[list[int]]:
    """The groups of two or more, each a first item and the later items alike to it."""
    joined = np.concatenate(pairs) if pairs else np.zeros((0, 2), dtype=np.int64)
    if not len(joined):
        return []
    joined = joined[np.lexsort((joined[:, 1], joined[:, 0]))]  # by first item, then second
    starts = np.searchsorted(joined[:, 0], np.arange(count + 1))
    grouped = np.zeros(count, dtype=bool)
    groups: list[list[int]] = []
    for first in np.unique(joined[:, 0]).tolist():
        if grouped[first]:
            continue
        later = joined[starts[first]:starts[first + 1], 1]
        later = later[~grouped[later]]
        if len(later):
            grouped[first] = True
            grouped[later] = True
            groups.append([first, *later.tolist()])
    return groups
