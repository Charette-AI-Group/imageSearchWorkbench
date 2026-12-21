"""The real text half of the AI model, for Describe It, with CLIP's own tokenizer files.

Skipped unless the text half has been downloaded on this computer (by the
app, when Index Images is pressed with Describe It chosen): the other tests
use stand-ins, so this is what checks the tokenizer, the model and the image
index agree. The last test needs the image half too.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.services.imageIndex.clipTokenizer import ClipTokenizer
from imageSearchWorkbench.services.imageIndex.embeddingModel import (
    OnnxImageEmbedder,
    OnnxTextEmbedder,
)
from imageSearchWorkbench.services.imageIndex.imagePixels import modelInput, readPicture
from imageSearchWorkbench.services.imageIndex.modelFiles import defaultImageModel
from imageSearchWorkbench.services.imageIndex.tiles import wholePicture

installedDir = (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / appConfig.appName
                / "models" / defaultImageModel.id)
text = defaultImageModel.text
pytestmark = pytest.mark.skipif(
    not all((installedDir / file.fileName).is_file() for file in text.files()),
    reason="the AI model's text half is not downloaded on this computer")


@pytest.fixture(scope="module")
def tokenizer() -> ClipTokenizer:
    return ClipTokenizer.fromFiles(installedDir / text.vocabulary.fileName,
                                   installedDir / text.merges.fileName)


@pytest.fixture(scope="module")
def reader(tokenizer) -> OnnxTextEmbedder:
    return OnnxTextEmbedder(installedDir / text.model.fileName, tokenizer, appConfig.indexThreads)


def testTheTokenizerGivesClipsOwnIds(tokenizer) -> None:
    assert tokenizer.encode("a photo of a cat") == [49406, 320, 1125, 539, 320, 2368, 49407]
    assert tokenizer.encode("A red canoe on a lake at sunset!") == [
        49406, 320, 736, 23503, 525, 320, 2553, 536, 3424, 256, 49407]


def testADescriptionBecomesAVectorOfLengthOneThePicturesSize(reader) -> None:
    vector = reader.embed("a red canoe on a lake")
    assert vector.shape == (512,) and np.isclose(np.linalg.norm(vector), 1, atol=1e-4)


def picture(path: Path, paint) -> Path:
    image = QImage(800, 600, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint(painter)
    painter.end()
    image.save(str(path))
    return path


def redDisc(painter: QPainter) -> None:
    painter.setBrush(QColor("#d02020"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(400, 300), 200, 200)


def stripes(painter: QPainter) -> None:
    for row in range(0, 600, 60):
        painter.fillRect(0, row, 800, 30, QColor("black"))
        painter.fillRect(0, row + 30, 800, 30, QColor("#f0d000"))


@pytest.mark.skipif(not (installedDir / defaultImageModel.imageFile.fileName).is_file(),
                    reason="the AI model's image half is not downloaded on this computer")
def testWordsPointTheWayOfThePicturesThatShowThem(reader, tmp_path) -> None:
    looker = OnnxImageEmbedder(installedDir / defaultImageModel.imageFile.fileName,
                               appConfig.indexThreads)

    def seen(path: Path) -> np.ndarray:
        image = readPicture(str(path), appConfig.indexReadEdge)
        return looker.embed(modelInput(image, [wholePicture], defaultImageModel))[0]

    disc = seen(picture(tmp_path / "disc.png", redDisc))
    striped = seen(picture(tmp_path / "stripes.png", stripes))
    circle = reader.embed("a red circle")
    bands = reader.embed("black and yellow stripes")
    assert disc @ circle > striped @ circle
    assert striped @ bands > disc @ bands
