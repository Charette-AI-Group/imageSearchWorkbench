"""The real AI model, run through the same steps as the indexing job.

Skipped unless the model has been downloaded on this computer (by the app, the
first time Describe Images is pressed): the other tests use a stand-in, so this
is what checks that the model, its inputs and the preparation agree.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services.imageIndex.embeddingModel import OnnxImageEmbedder
from imageSearchWorkbench.services.imageIndex.imagePixels import modelInput, readPicture
from imageSearchWorkbench.services.imageIndex.modelFiles import defaultImageModel
from imageSearchWorkbench.services.imageIndex.tiles import tileBoxes

installedModel = (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / appConfig.appName
                  / "models" / defaultImageModel.id / defaultImageModel.imageFile.fileName)
pytestmark = pytest.mark.skipif(not installedModel.is_file(),
                                reason="the AI model is not downloaded on this computer")


@pytest.fixture(scope="module")
def embedder() -> OnnxImageEmbedder:
    return OnnxImageEmbedder(installedModel, appConfig.indexThreads)


def disc(path: Path, size: tuple[int, int]) -> Path:
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#d02020"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(size[0] / 2, size[1] / 2), size[1] / 3, size[1] / 3)
    painter.end()
    image.save(str(path))
    return path


def stripes(path: Path) -> Path:
    image = QImage(800, 600, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    for row in range(0, 600, 60):
        painter.fillRect(0, row, 800, 30, QColor("black"))
        painter.fillRect(0, row + 30, 800, 30, QColor("#f0d000"))
    painter.end()
    image.save(str(path))
    return path


def describe(embedder: OnnxImageEmbedder, path: Path) -> np.ndarray:
    picture = readPicture(str(path), appConfig.indexReadEdge)
    return embedder.embed(modelInput(picture, tileBoxes(appConfig.indexTileGrid),
                                     defaultImageModel))


def testEachTileGetsAVectorOfLengthOne(embedder, tmp_path) -> None:
    vectors = describe(embedder, disc(tmp_path / "disc.jpg", (800, 600)))
    assert vectors.shape == (10, 512)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)


def testACopyAtAnotherSizeLooksTheSameAndAnotherPictureDoesNot(embedder, tmp_path) -> None:
    original = describe(embedder, disc(tmp_path / "disc.jpg", (1600, 1200)))[0]
    smaller = describe(embedder, disc(tmp_path / "small.png", (400, 300)))[0]
    other = describe(embedder, stripes(tmp_path / "stripes.jpg"))[0]
    assert original @ smaller > 0.95
    assert original @ other < original @ smaller - 0.1
