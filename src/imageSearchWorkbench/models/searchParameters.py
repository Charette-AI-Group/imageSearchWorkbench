"""What a search asks for - plain data, no Qt.

One dataclass per kind of criterion, gathered in SearchParameters. To add a new
search option: give it a dataclass here (with `enabled`), a field on
SearchParameters, a section widget under ui/searchParameters/, and any checks
in services/searchParametersService.py.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from imageSearchWorkbench import appConfig

defaultExtensions: tuple[str, ...] = (
    "jpg", "jpeg", "png", "tif", "tiff", "bmp", "gif", "webp", "heic",
)


class DateSource(StrEnum):
    exifTaken = "exifTaken"  # EXIF DateTimeOriginal
    fileModified = "fileModified"


class SimilarityMode(StrEnum):
    duplicates = "duplicates"  # groups of near-identical images within the folders
    similarTo = "similarTo"  # images that look like one reference image


class SimilarityMethod(StrEnum):
    perceptualHash = "perceptualHash"
    aiEmbedding = "aiEmbedding"


@dataclass
class FolderCriteria:
    folders: list[Path] = field(default_factory=list)
    includeSubfolders: bool = True
    extensions: tuple[str, ...] = defaultExtensions


@dataclass
class DateExifCriteria:
    enabled: bool = False
    filterByDate: bool = False
    dateSource: DateSource = DateSource.exifTaken
    fromDate: datetime.date = field(
        default_factory=lambda: datetime.date.today().replace(month=1, day=1)
    )
    toDate: datetime.date = field(default_factory=datetime.date.today)
    cameraMake: str = ""  # matched as "contains", case ignored
    cameraModel: str = ""
    # A whole file name or any part of one, matched as "contains", case ignored.
    fileNameText: str = ""
    requireGps: bool = False


@dataclass
class SimilarityCriteria:
    enabled: bool = False
    mode: SimilarityMode = SimilarityMode.duplicates
    referenceImage: Path | None = None
    method: SimilarityMethod = SimilarityMethod.perceptualHash
    thresholdPercent: int = 90


@dataclass
class TextSearchCriteria:
    enabled: bool = False
    query: str = ""
    modelName: str = field(default_factory=lambda: appConfig.textSearchModels[0])
    maxResults: int = 50


@dataclass
class SearchParameters:
    folder: FolderCriteria = field(default_factory=FolderCriteria)
    dateExif: DateExifCriteria = field(default_factory=DateExifCriteria)
    similarity: SimilarityCriteria = field(default_factory=SimilarityCriteria)
    textSearch: TextSearchCriteria = field(default_factory=TextSearchCriteria)
