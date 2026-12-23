"""What a search asks for - plain data, no Qt.

The tab asks three things, in order: where to look (FolderCriteria), what to
look for (the file name, and one SearchKind with its options), and what to
narrow it down by (FilterCriteria). Every criterion is in force once it says
something: an empty name, no date range or no camera leaves every image in.

To add a search option: give it a field or dataclass here, a control in the
step it belongs to under ui/searchParameters/, and any checks in
services/searchParametersService.py.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

defaultExtensions: tuple[str, ...] = (
    "jpg", "jpeg", "png", "tif", "tiff", "bmp", "gif", "webp", "heic",
)


class DateSource(StrEnum):
    exifTaken = "exifTaken"  # EXIF DateTimeOriginal
    fileModified = "fileModified"


class SearchKind(StrEnum):
    """What the images must look like, besides their name: one kind per search."""

    anything = "anything"  # no condition on what the picture shows
    duplicates = "duplicates"  # groups of near-identical images within the folders
    similarTo = "similarTo"  # images that look like one reference image
    description = "description"  # images matching words, through an AI model


class SimilarityMethod(StrEnum):
    perceptualHash = "perceptualHash"
    aiEmbedding = "aiEmbedding"
    croppedCopy = "croppedCopy"  # Like an Image only: copies, and what a print was made from


@dataclass
class FolderCriteria:
    folders: list[Path] = field(default_factory=list)
    includeSubfolders: bool = True
    extensions: tuple[str, ...] = defaultExtensions


@dataclass
class FilterCriteria:
    """Step 3, Narrow It Down: each filter applies once it is set."""

    filterByDate: bool = False
    dateSource: DateSource = DateSource.exifTaken
    fromDate: datetime.date = field(
        default_factory=lambda: datetime.date.today().replace(month=1, day=1)
    )
    toDate: datetime.date = field(default_factory=datetime.date.today)
    cameraMake: str = ""  # matched as "contains", case ignored
    cameraModel: str = ""
    requireGps: bool = False


@dataclass
class SimilarityCriteria:
    """The options of Duplicates and Like an Image."""

    referenceImage: Path | None = None
    # Each kind keeps a method of its own, as Duplicates cannot use Like an Image's first one.
    duplicatesMethod: SimilarityMethod = SimilarityMethod.perceptualHash
    likeMethod: SimilarityMethod = SimilarityMethod.croppedCopy
    thresholdPercent: int = 90
    maxResults: int = 5  # Like an Image: how many of the most alike are listed


@dataclass
class TextSearchCriteria:
    """The options of Describe It, which reads the description with the image index's model."""

    query: str = ""
    maxResults: int = 50  # the best matches listed


@dataclass
class SearchParameters:
    folder: FolderCriteria = field(default_factory=FolderCriteria)
    # A whole file name or any part of one, with * ? and ; (fileNamePatternService).
    fileNameText: str = ""
    kind: SearchKind = SearchKind.anything
    filters: FilterCriteria = field(default_factory=FilterCriteria)
    similarity: SimilarityCriteria = field(default_factory=SimilarityCriteria)
    textSearch: TextSearchCriteria = field(default_factory=TextSearchCriteria)
