"""Finding the image a picture was cut from, among many: a first look at all, then a second.

Every image is read once, small, and its thumbnail kept (thumbnailStore.py);
that first search takes minutes on a hard drive, and the next ones seconds.
The picture is laid over every thumbnail (toneFit.py), and the closeLooks
likeliest images are read again, larger, to compare their fine detail
(detailFit.py). Only those get a percentage; the rest are not it.

It finds images that show more than the picture, or as much. An image that is
itself a crop of the picture is not found.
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
from imageSearchWorkbench.services.duplicates.perceptualHash import readSmall
from imageSearchWorkbench.services.duplicates.pictureReading import keptOrRead

closeLooks = 30  # the images whose detail is compared; a true original came first by tone
notLookedAt = -1  # percent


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
    picture = withoutBorder(picture)
    likeliest = toneFit.bestFits(picture, thumbnails, closeLooks, shouldStop)
    if likeliest is None:
        return None
    with ThreadPoolExecutor(max_workers=appConfig.indexThreads) as pool:
        larger = list(pool.map(lambda place: greyAtEdge(paths[place], detailFit.detailEdge),
                               likeliest))
    # One deleted since its thumbnail was kept cannot be read any more.
    places = [place for place, image in zip(likeliest, larger, strict=True) if image is not None]
    fits = detailFit.fitsAmong(picture, [image for image in larger if image is not None],
                               shouldStop)
    if fits is None:
        return None
    percents[places] = np.clip(np.floor(fits * 100 + 0.5), 0, 100).astype(np.int64)
    return percents
