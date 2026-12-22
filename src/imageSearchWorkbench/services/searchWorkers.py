"""The threads behind the Search Results tab.

Walking folders and decoding images are both slow, so neither runs on the
interface thread. Each worker can be asked to stop; it ends at its next check,
which is how a new search cuts the previous one short.

QImage, unlike QPixmap, may be made on any thread, so thumbnails cross back
to the interface as QImage and become icons there. Thumbnails are read on
demand - only the ones the strip shows or is about to - because a full-width
picture for every result would not fit in memory.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QImage, QImageReader

from imageSearchWorkbench.models.searchParameters import SearchKind, SearchParameters
from imageSearchWorkbench.services import imageSearchService
from imageSearchWorkbench.services.describeIt import describeItSearch
from imageSearchWorkbench.services.duplicates import duplicateSearch, likeImageSearch

logger = logging.getLogger(__name__)


class StoppableWorker(QThread):
    def __init__(self, parent: object | None = None) -> None:
        super().__init__(parent)
        self.stopRequested = False

    def requestStop(self) -> None:
        self.stopRequested = True

    def shouldStop(self) -> bool:
        return self.stopRequested


class SearchWorker(StoppableWorker):
    """Finds the images matching one set of search parameters."""

    # A SearchOutcome.
    searchFinished = Signal(object)
    # A line of news from a long search, such as Duplicates reading images.
    searchProgress = Signal(str)

    def __init__(self, parameters: SearchParameters, parent: object | None = None) -> None:
        super().__init__(parent)
        self.parameters = parameters

    def run(self) -> None:
        if self.parameters.kind == SearchKind.duplicates:
            outcome = duplicateSearch.findDuplicates(self.parameters, self.shouldStop,
                                                     self.searchProgress.emit)
        elif self.parameters.kind == SearchKind.similarTo:
            outcome = likeImageSearch.findLikeImage(self.parameters, self.shouldStop,
                                                    self.searchProgress.emit)
        elif self.parameters.kind == SearchKind.description:
            outcome = describeItSearch.findDescribed(self.parameters, self.shouldStop,
                                                     self.searchProgress.emit)
        else:
            outcome = imageSearchService.findImages(self.parameters, self.shouldStop)
        if self.parameters.kind != SearchKind.anything:
            # What the images show was compared: their sizes help tell copies apart.
            outcome.fileSizes = imageSearchService.fileSizes(outcome.images, self.shouldStop)
        self.searchFinished.emit(outcome)


def loadThumbnail(path: Path, width: int, height: int | None = None) -> QImage:
    """`path` scaled to fit `width` x `height`, turned upright; a null QImage if unreadable.

    Never enlarged: a picture smaller than the box comes back at its own size.
    """
    height = width if height is None else height
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)  # honour the camera's orientation tag
    original = reader.size()
    longest = max(width, height)
    if original.isValid() and (original.width() > longest or original.height() > longest):
        # Asking the reader for a smaller size lets JPEG decode at a fraction of the cost.
        # A square box of the longer side, as the orientation tag may yet turn the picture.
        reader.setScaledSize(
            original.scaled(QSize(longest, longest), Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    if image.isNull():
        logger.info("No thumbnail for %s: %s", path, reader.errorString())
        return QImage()
    if image.width() > width or image.height() > height:
        image = image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image


class ThumbnailLoader(StoppableWorker):
    """Reads the thumbnails the strip asks for, when it asks, at the size it asks.

    It runs until stopped, waiting for requests. Each request replaces the ones
    still waiting, so scrolling quickly past images never queues them up: what
    is on screen now is what gets read next, in the order asked.
    """

    # (index into images, width, height, QImage - null when the file cannot be shown)
    thumbnailReady = Signal(int, int, int, QImage)

    def __init__(self, images: list[Path], parent: object | None = None) -> None:
        super().__init__(parent)
        self.images = list(images)
        self.pending: list[tuple[int, int, int]] = []
        self.condition = threading.Condition()

    def want(self, indexes: list[int], width: int, height: int) -> None:
        """Read `indexes` at `width` x `height`, dropping whatever was still waiting."""
        with self.condition:
            self.pending = [(index, width, height) for index in indexes
                            if 0 <= index < len(self.images)]
            self.condition.notify()

    def replaceImage(self, index: int, path: Path) -> None:
        """The image at `index` was renamed: read it from `path` from now on."""
        with self.condition:
            if 0 <= index < len(self.images):
                self.images[index] = path

    def requestStop(self) -> None:
        with self.condition:
            super().requestStop()
            self.condition.notify()

    def nextRequest(self) -> tuple[int, int, int] | None:
        with self.condition:
            while not self.pending and not self.stopRequested:
                self.condition.wait()
            return None if self.stopRequested else self.pending.pop(0)

    def run(self) -> None:
        while (request := self.nextRequest()) is not None:
            index, width, height = request
            with self.condition:
                path = self.images[index]
            self.thumbnailReady.emit(index, width, height, loadThumbnail(path, width, height))
