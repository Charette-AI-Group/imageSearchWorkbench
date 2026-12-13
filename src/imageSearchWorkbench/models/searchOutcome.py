"""What a search found - plain data, no Qt."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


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

    @property
    def truncated(self) -> bool:
        return self.matchedCount > len(self.images)
