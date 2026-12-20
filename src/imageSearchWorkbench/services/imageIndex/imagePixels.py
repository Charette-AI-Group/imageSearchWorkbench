"""Reading a picture and preparing it, and its tiles, the way the model was trained.

A picture is read once, already scaled down (JPEG decodes much faster that
way) and turned upright by its orientation tag. Each tile is cut from that,
its shortest edge scaled to the model's size, its middle cropped square, and
its colours scaled and normalised per channel - the CLIP recipe.

QImage, not a widget, so this runs on the indexing thread.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QImageReader

from imageSearchWorkbench.models.imageIndex import ImageModel
from imageSearchWorkbench.services.imageIndex.tiles import Box, pixelBox


class UnreadablePicture(Exception):
    """The file could not be read as a picture."""


def readPicture(path: str, readEdge: int) -> QImage:
    """The picture upright, as RGB, its shortest edge at most `readEdge` px."""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    original = reader.size()
    if original.isValid() and min(original.width(), original.height()) > readEdge:
        # The orientation tag may yet swap width and height, which keeps the shortest edge.
        reader.setScaledSize(original.scaled(QSize(readEdge, readEdge),
                                             Qt.AspectRatioMode.KeepAspectRatioByExpanding))
    image = reader.read()
    if image.isNull():
        raise UnreadablePicture(reader.errorString())
    return image.convertToFormat(QImage.Format.Format_RGB888)


def squareCrop(image: QImage, size: int) -> QImage:
    """Shortest edge scaled to `size`, then the middle `size` x `size` square."""
    scaled = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                          Qt.TransformationMode.SmoothTransformation)
    left = (scaled.width() - size) // 2
    top = (scaled.height() - size) // 2
    return scaled.copy(left, top, size, size)


def rgbArray(image: QImage) -> np.ndarray:
    """An RGB888 QImage as a height x width x 3 array of bytes, copied out of it."""
    width, height = image.width(), image.height()
    rows = np.frombuffer(image.constBits(), dtype=np.uint8,
                         count=image.bytesPerLine() * height).reshape(height, image.bytesPerLine())
    return rows[:, :width * 3].reshape(height, width, 3).copy()  # lines are padded to 4 bytes


def modelInput(picture: QImage, boxes: list[Box], model: ImageModel) -> np.ndarray:
    """One prepared square per box, as the model takes them: n x 3 x size x size, float32."""
    size = model.inputSize
    mean = np.asarray(model.mean, dtype=np.float32)
    std = np.asarray(model.std, dtype=np.float32)
    batch = np.empty((len(boxes), 3, size, size), dtype=np.float32)
    for index, box in enumerate(boxes):
        tile = picture.copy(*pixelBox(box, picture.width(), picture.height()))
        pixels = rgbArray(squareCrop(tile, size)).astype(np.float32) / 255.0
        batch[index] = ((pixels - mean) / std).transpose(2, 0, 1)
    return batch
