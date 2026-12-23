"""Finding copies of a picture, or the image it was cut from, among many, in two looks.

Every image is read once, small, and its thumbnail kept (thumbnailStore.py);
that first search takes minutes on a hard drive, and the next ones seconds.
The picture is laid over every thumbnail (toneFit.py), and the closeLooks
likeliest images are read again, larger, to compare their fine detail
(detailFit.py). Only those get a percentage; the rest are not it.

It finds images that show more than the picture, or as much. An image that is
itself a crop of the picture is not found.

A picture with hardly any contrast, such as a blank page or fireworks at night,
gives those looks nothing to go by. Its copies are found by perceptual hash as
well, among the images as plain and as bright as it is.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.services.croppedCopy import detailFit, toneFit
from imageSearchWorkbench.services.croppedCopy.placing import fitted, greyArray, withoutBorder
from imageSearchWorkbench.services.croppedCopy.thumbnailStore import ThumbnailStore, storeFileName
from imageSearchWorkbench.services.duplicates.duplicateGroups import alikeByHash
from imageSearchWorkbench.services.duplicates.perceptualHash import (
    hashImage,
    hashOfQImage,
    readSmall,
)
from imageSearchWorkbench.services.duplicates.pictureReading import keptOrRead

closeLooks = 30  # the images whose detail is compared; a true original came first by tone
notLookedAt = -1  # percent
# Grey levels. A picture with less contrast is compared by hash too: twice what a patch of an
# image needs for the first look, as part of a picture may have less than all of it.
plainContrast = 2 * toneFit.minContrast


def greyAtEdge(path: Path, edge: int) -> np.ndarray | None:
    """The picture's grey levels, its longest side at `edge` px; None if it cannot be read."""
    image = readSmall(path)
    return None if image.isNull() else greyArray(fitted(image, edge))


def thumbnailOf(path: Path) -> np.ndarray | None:
    return greyAtEdge(path, toneFit.thumbnailEdge)


def thumbnailsOf(stamps: list[FileStamp], shouldStop: Callable[[], bool],
                 onProgress: Callable[[str], None]) -> dict[str, np.ndarray | None] | None:
    """Each image's thumbnail by fileKey (None: not a picture); None if stopped."""
    store = ThumbnailStore(appConfig.imageIndexDir / storeFileName)
    try:
        return keptOrRead(stamps, store, thumbnailOf, shouldStop, onProgress)
    finally:
        store.close()


def alikeByCrop(picture: QImage, paths: Sequence[Path], thumbnails: Sequence[np.ndarray],
                shouldStop: Callable[[], bool]) -> np.ndarray | None:
    """How well `picture` fits inside the image at each path, in whole percent; None if stopped.

    `thumbnails` are those images', in the same order. notLookedAt for the images
    that the first look rules out.
    """
    percents = np.full(len(paths), notLookedAt, dtype=np.int64)
    inner = withoutBorder(picture)
    likeliest = toneFit.bestFits(inner, thumbnails, closeLooks, shouldStop)
    if likeliest is None:
        return None
    with ThreadPoolExecutor(max_workers=appConfig.indexThreads) as pool:
        larger = list(pool.map(lambda place: greyAtEdge(paths[place], detailFit.detailEdge),
                               likeliest))
    # One deleted since its thumbnail was kept cannot be read any more.
    places = [place for place, image in zip(likeliest, larger, strict=True) if image is not None]
    images = [image for image in larger if image is not None]
    fits = detailFit.fitsAmong(inner, images, shouldStop)
    if fits is None:
        return None
    fits = np.maximum(fits, detailFit.wholeFits(picture, images))
    percents[places] = np.clip(np.floor(fits * 100 + 0.5), 0, 100).astype(np.int64)
    levels = greyArray(fitted(picture, toneFit.thumbnailEdge))
    if levels.std() < plainContrast:
        percents = np.maximum(percents, alikeIfPlain(picture, levels, paths, thumbnails))
    return percents


def alikeIfPlain(picture: QImage, levels: np.ndarray, paths: Sequence[Path],
                 thumbnails: Sequence[np.ndarray]) -> np.ndarray:
    """How alike by perceptual hash the closeLooks images nearest in brightness and contrast
    are to a plain picture, in whole percent; `levels` is its own thumbnail."""
    percents = np.full(len(paths), notLookedAt, dtype=np.int64)
    apart = [abs(image.mean() - levels.mean()) + abs(image.std() - levels.std())
             for image in thumbnails]
    nearest = np.argsort(apart, kind="stable")[:closeLooks].tolist()
    with ThreadPoolExecutor(max_workers=appConfig.indexThreads) as pool:
        hashes = list(pool.map(lambda place: hashImage(paths[place]), nearest))
    read = [(place, each) for place, each in zip(nearest, hashes, strict=True) if each is not None]
    if read:
        own = hashOfQImage(picture)
        percents[[place for place, _ in read]] = alikeByHash(
            own.shape, own.colour, np.array([each.shape for _, each in read], dtype=np.uint64),
            np.array([each.colour for _, each in read]))
    return percents
