"""How many image files a search folder holds, by file type."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class CountCriteria:
    """What counts: the file types, and whether subfolders are counted too."""

    includeSubfolders: bool
    extensions: tuple[str, ...]


@dataclass
class FolderImageCount:
    folder: Path
    criteria: CountCriteria
    byType: dict[str, int] = field(default_factory=dict)  # extension -> files
    found: bool = True  # False: the folder is not there
    unreadableFolders: int = 0  # folders under it that could not be read
    complete: bool = True  # False: stopped before the end, so the numbers are short

    @property
    def total(self) -> int:
        return sum(self.byType.values())
