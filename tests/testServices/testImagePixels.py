"""Tests for the tiles described, and preparing pictures for the model."""

from __future__ import annotations

import numpy as np
import pytest
from indexFixtures import makePicture
from PySide6.QtGui import QColor, QImage

from imageSearchWorkbench.services.imageIndex import imagePixels
from imageSearchWorkbench.services.imageIndex.modelFiles import clipVitB32
from imageSearchWorkbench.services.imageIndex.tiles import pixelBox, tileBoxes, wholePicture


def testTheWholePictureComesFirstThenTheGrid() -> None:
    boxes = tileBoxes(3)
    assert len(boxes) == 10 and boxes[0] == wholePicture
    assert boxes[1] == (0.0, 0.0, 0.5, 0.5)
    assert boxes[-1] == (0.5, 0.5, 1.0, 1.0)


def testTilesOverlapByHalfAndCoverThePicture() -> None:
    lefts = sorted({box[0] for box in tileBoxes(3)[1:]})
    assert lefts == [0.0, 0.25, 0.5]
    assert all(box[2] - box[0] == 0.5 for box in tileBoxes(3)[1:])


def testAGridOfOneIsTheWholePictureOnly() -> None:
    assert tileBoxes(1) == [wholePicture]


def testABoxInPixelsIsNeverEmpty() -> None:
    assert pixelBox((0.25, 0.5, 0.75, 1.0), 400, 300) == (100, 150, 200, 150)
    assert pixelBox((0.5, 0.5, 0.5, 0.5), 10, 10)[2:] == (1, 1)


def testAPictureIsReadWithItsShortestEdgeCapped(tmp_path) -> None:
    path = makePicture(tmp_path / "wide.png", "#204080", size=(1200, 600))
    picture = imagePixels.readPicture(str(path), 448)
    assert (picture.width(), picture.height()) == (896, 448)
    assert picture.format() == QImage.Format.Format_RGB888


def testASmallPictureIsNotEnlarged(tmp_path) -> None:
    path = makePicture(tmp_path / "small.png", "#204080", size=(64, 48))
    picture = imagePixels.readPicture(str(path), 448)
    assert (picture.width(), picture.height()) == (64, 48)


def testAFileThatIsNoPictureSaysSo(tmp_path) -> None:
    path = tmp_path / "notes.jpg"
    path.write_text("not a picture")
    with pytest.raises(imagePixels.UnreadablePicture):
        imagePixels.readPicture(str(path), 448)


def testPixelsComeOutRowByRowWithoutLinePadding() -> None:
    image = QImage(3, 2, QImage.Format.Format_RGB888)  # 9 bytes a line, padded to 12
    image.fill(QColor(10, 20, 30))
    image.setPixelColor(2, 1, QColor(200, 100, 50))
    pixels = imagePixels.rgbArray(image)
    assert pixels.shape == (2, 3, 3)
    assert pixels[0, 0].tolist() == [10, 20, 30]
    assert pixels[1, 2].tolist() == [200, 100, 50]


def testEachBoxBecomesANormalisedSquareInTheModelsLayout() -> None:
    picture = QImage(400, 300, QImage.Format.Format_RGB888)
    picture.fill(QColor(255, 0, 0))
    batch = imagePixels.modelInput(picture, tileBoxes(3), clipVitB32)
    assert batch.shape == (10, 3, 224, 224) and batch.dtype == np.float32
    red = (1.0 - clipVitB32.mean[0]) / clipVitB32.std[0]
    green = (0.0 - clipVitB32.mean[1]) / clipVitB32.std[1]
    assert np.allclose(batch[:, 0], red, atol=1e-4)
    assert np.allclose(batch[:, 1], green, atol=1e-4)


def testATileSeesOnlyItsPartOfThePicture() -> None:
    picture = QImage(400, 400, QImage.Format.Format_RGB888)
    picture.fill(QColor(0, 0, 0))
    for x in range(200, 400):  # the right half white
        for y in range(400):
            picture.setPixelColor(x, y, QColor(255, 255, 255))
    batch = imagePixels.modelInput(picture, [(0.0, 0.0, 0.5, 0.5), (0.5, 0.0, 1.0, 0.5)],
                                   clipVitB32)
    assert batch[0].mean() < 0 < batch[1].mean()  # dark tile, light tile
