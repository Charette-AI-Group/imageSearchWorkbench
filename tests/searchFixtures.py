"""Search parameters shared by the service and UI tests."""

from __future__ import annotations

import datetime
from pathlib import Path

from imagesSearchTool.models.searchParameters import (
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
