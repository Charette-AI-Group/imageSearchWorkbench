"""Search parameters shared by the service and UI tests."""

from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtGui import QColor, QImage

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    SearchParameters,
    SimilarityMethod,
    SimilarityMode,
)


def withFolder(folder: Path) -> SearchParameters:
    parameters = SearchParameters()
    parameters.folder.folders = [folder]
    return parameters


def everythingSet(tmp_path) -> SearchParameters:
    parameters = withFolder(tmp_path)
    parameters.folder.includeSubfolders = False
    parameters.folder.extensions = ("png",)
    dateExif = parameters.dateExif
    dateExif.enabled = dateExif.filterByDate = dateExif.requireGps = True
    dateExif.dateSource = DateSource.fileModified
    dateExif.fromDate = datetime.date(2020, 2, 3)
    dateExif.toDate = datetime.date(2021, 4, 5)
    dateExif.cameraMake = "Canon"
    dateExif.fileNameText = "IMG_20"
    similarity = parameters.similarity
    similarity.enabled = True
    similarity.mode = SimilarityMode.similarTo
    similarity.referenceImage = tmp_path / "ref.jpg"
    similarity.method = SimilarityMethod.aiEmbedding
    similarity.thresholdPercent = 77
    parameters.textSearch.enabled = True
    parameters.textSearch.query = "dog"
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
