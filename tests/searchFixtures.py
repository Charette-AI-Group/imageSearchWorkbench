"""Search parameters shared by the service and UI tests."""

from __future__ import annotations

import datetime
import random
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    SearchKind,
    SearchParameters,
    SimilarityMethod,
)
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath


def withFolder(folder: Path) -> SearchParameters:
    parameters = SearchParameters()
    parameters.folder.folders = [folder]
    return parameters


def everythingSet(tmp_path) -> SearchParameters:
    """Every field away from its default, so a round trip that drops one shows."""
    parameters = withFolder(tmp_path)
    parameters.folder.includeSubfolders = False
    parameters.folder.extensions = ("png",)
    parameters.fileNameText = "IMG_20"
    parameters.kind = SearchKind.similarTo
    filters = parameters.filters
    filters.filterByDate = filters.requireGps = True
    filters.dateSource = DateSource.fileModified
    filters.fromDate = datetime.date(2020, 2, 3)
    filters.toDate = datetime.date(2021, 4, 5)
    filters.cameraMake = "Canon"
    filters.cameraModel = "EOS R6"
    similarity = parameters.similarity
    similarity.referenceImage = tmp_path / "ref.jpg"
    similarity.duplicatesMethod = similarity.likeMethod = SimilarityMethod.aiEmbedding
    similarity.thresholdPercent = 77
    similarity.maxResults = 8
    parameters.textSearch.query = "dog"
    parameters.textSearch.modelName = "SigLIP So400m (Local)"
    parameters.textSearch.maxResults = 12
    return parameters


def makeImages(folder: Path, *names: str, size: tuple[int, int] = (40, 30)) -> list[Path]:
    """Real, small image files, so thumbnails can be read from them."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in names:
        image = QImage(*size, QImage.Format.Format_RGB32)
        image.fill(QColor("#3070c0"))
        path = folder / name
        assert image.save(str(path)), path
        paths.append(path)
    return paths


def makePicture(path: Path, seed: int, size: tuple[int, int] = (240, 180)) -> Path:
    """A picture with shapes and colours of its own, drawn from `seed`."""
    pick = random.Random(seed)
    width, height = size
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(pick.randrange(256), pick.randrange(256), pick.randrange(256)))
    painter = QPainter(image)
    for _ in range(10):
        painter.fillRect(pick.randrange(width), pick.randrange(height),
                         pick.randrange(20, width // 2), pick.randrange(20, height // 2),
                         QColor(pick.randrange(256), pick.randrange(256), pick.randrange(256)))
    painter.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    assert image.save(str(path), quality=95), path
    return path


def saveCopy(source: Path, target: Path, scale: float = 1.0, quality: int = 90) -> Path:
    """A copy of the picture at `source`, resized by `scale` and saved again."""
    image = QImage(str(source))
    if scale != 1.0:
        image = image.scaled(round(image.width() * scale), round(image.height() * scale),
                             Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    target.parent.mkdir(parents=True, exist_ok=True)
    assert image.save(str(target), quality=quality), target
    return target


def describe(stamps: list[FileStamp], vectors: list[np.ndarray]) -> None:
    """Put whole-picture vectors (and one tile each) in the image index, as if described."""
    store = IndexStore(indexPath(appConfig.imageIndexDir, modelFiles.defaultImageModel.id))
    for stamp, vector in zip(stamps, vectors, strict=True):
        vector = vector / np.linalg.norm(vector)
        tiles = np.stack([vector, np.roll(vector, 1)])
        store.put(stamp, np.zeros((2, 4), np.float32), tiles)
    store.close()


def stampOf(path: Path) -> FileStamp:
    status = path.stat()
    return FileStamp(path, status.st_mtime, status.st_size)


def likeSearch(folder: Path, picture: Path, percent: int = 90,
               method: SimilarityMethod = SimilarityMethod.perceptualHash) -> SearchParameters:
    """Like an Image for `picture`, in `folder` and its subfolders."""
    parameters = withFolder(folder)
    parameters.kind = SearchKind.similarTo
    parameters.similarity.referenceImage = picture
    parameters.similarity.thresholdPercent = percent
    parameters.similarity.likeMethod = method
    return parameters
