"""The threads behind the Search Results tab.

Walking folders and decoding images are both slow, so neither runs on the
interface thread. Each worker can be asked to stop; it ends at its next check,
which is how a new search cuts the previous one short.

QImage, unlike QPixmap, may be made on any thread, so thumbnails cross back
to the interface as QImage and become icons there.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QImage, QImageReader

from imagesSearchTool.models.searchParameters import SearchParameters
from imagesSearchTool.services import imageSearchService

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

    def __init__(self, parameters: SearchParameters, parent: object | None = None) -> None:
        super().__init__(parent)
        self.parameters = parameters

    def run(self) -> None:
        self.searchFinished.emit(imageSearchService.findImages(self.parameters, self.shouldStop))


def loadThumbnail(path: Path, size: int) -> QImage:
    """`path` scaled to fit `size` square, turned upright; a null QImage if it cannot be read."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)  # honour the camera's orientation tag
    original = reader.size()
    if original.isValid() and (original.width() > size or original.height() > size):
        # Asking the reader for the small size lets JPEG decode at a fraction of the cost.
        reader.setScaledSize(original.scaled(QSize(size, size), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        logger.info("No thumbnail for %s: %s", path, reader.errorString())
        return QImage()
    if image.width() > size or image.height() > size:
        image = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image


class ThumbnailWorker(StoppableWorker):
    """Reads small versions of `images`, in order, reporting each as it is ready."""

    # (index into images, QImage - null when the file cannot be shown)
    thumbnailReady = Signal(int, QImage)

    def __init__(self, images: list[Path], size: int, parent: object | None = None) -> None:
        super().__init__(parent)
        self.images = list(images)
        self.size = size

    def run(self) -> None:
        for index, path in enumerate(self.images):
            if self.shouldStop():
                return
            self.thumbnailReady.emit(index, loadThumbnail(path, self.size))
