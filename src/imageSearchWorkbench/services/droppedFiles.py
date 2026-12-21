"""What a drop from File Explorer holds, as far as the search is concerned.

Like an Image looks for one picture, so a drop is taken only when it is a
single file of a picture type; anything else - several files, a folder, a
document - is left for whatever else takes drops.
"""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.searchParameters import defaultExtensions


def pictureAmong(paths: list[Path]) -> Path | None:
    """The one picture dropped, or None when the drop is not exactly one picture file."""
    if len(paths) != 1:
        return None
    path = paths[0]
    isPicture = path.suffix.lower().lstrip(".") in defaultExtensions
    return path if isPicture and path.is_file() else None
