"""Search parameters shared by the service and UI tests."""

from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtGui import QColor, QImage

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    SearchKind,
    SearchParameters,
    SimilarityMethod,
)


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
    similarity.method = SimilarityMethod.aiEmbedding
    similarity.thresholdPercent = 77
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
