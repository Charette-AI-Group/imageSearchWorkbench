"""What a search found - plain data, no Qt."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from imageSearchWorkbench.models.searchParameters import SimilarityMethod


@dataclass
class SearchOutcome:
    # The images to show, in display order; at most appConfig.maxListedResults.
    images: list[Path] = field(default_factory=list)
    # How many matched in all, which is more than len(images) when the list was cut.
    matchedCount: int = 0
    # Criteria that were ticked but that the search cannot apply yet, as labels.
    notApplied: list[str] = field(default_factory=list)
    # Folders that could not be read, so their images may be missing.
    unreadableFolders: list[Path] = field(default_factory=list)
    stopped: bool = False

    # Why the search could not run, said in a dialog; "" when it ran.
    failure: str = ""

    # Duplicates only: images are listed group by group. groupOf is the group
    # of each listed image, parallel to `images` and numbered from 1 in the
    # order the groups are listed; matchedCount counts the images in groups.
    duplicates: bool = False
    groupOf: list[int] = field(default_factory=list)

    # Like an Image only: the picture looked for, and how alike to it each
    # listed image is, in percent, parallel to `images`, the most alike first.
    reference: Path | None = None
    alike: list[int] = field(default_factory=list)
    thresholdPercent: int = 0  # how alike they had to be
    referenceInFolders: bool = False  # the picture itself was among them, and left out
    method: SimilarityMethod | None = None  # how they were compared

    # Describe It only: the description looked for. The images are listed the
    # best match first; matchedCount is how many are listed.
    query: str = ""

    # Duplicates, Like an Image and Describe It: each listed image's size in bytes, as its
    # folder gives it, written after its name; an image that could not be read has none.
    fileSizes: dict[Path, int] = field(default_factory=dict)

    # Duplicates, Like an Image and Describe It: the images compared, and those left out.
    compared: int = 0
    notDescribed: int = 0  # by AI: left out, as not described yet
    unreadableImages: int = 0  # left out, as they cannot be read as pictures

    @property
    def groupCount(self) -> int:
        return len(set(self.groupOf))

    @property
    def truncated(self) -> bool:
        return self.matchedCount > len(self.images)
