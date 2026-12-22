"""Keeping a small grey thumbnail of each image on disk, so later searches need not read it.

Like a hash (duplicates/hashStore.py), a thumbnail is kept with its file's
modified time and size, and counts only while both are unchanged; a file that
cannot be read as a picture is kept with none, so it is not tried at every
search. A thumbnail takes about 4 KB here: some 130 MB for 30,000 images.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np

from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey

storeFileName = "greyThumbnails.sqlite"  # beside the image index
busySeconds = 30.0

schema = """
CREATE TABLE IF NOT EXISTS thumbnails (
    key TEXT PRIMARY KEY,       -- the path as Windows compares it
    path TEXT NOT NULL,
    modified REAL NOT NULL,
    size INTEGER NOT NULL,
    height INTEGER,             -- NULL: not readable as a picture
    levels BLOB                 -- grey, one byte a pixel, row by row
);
"""


class ThumbnailStore:
    def __init__(self, databasePath: Path) -> None:
        databasePath.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(databasePath), timeout=busySeconds)
        self.connection.executescript(schema)

    def close(self) -> None:
        self.connection.commit()
        self.connection.close()

    def save(self) -> None:
        self.connection.commit()

    def known(self, stamps: list[FileStamp]) -> dict[str, np.ndarray | None]:
        """The thumbnails kept for these very files, by fileKey; None for a file not a picture.

        In one pass over all that is kept: asking for 30,000 one by one takes ten times longer.
        """
        wanted = {fileKey(stamp.path): (stamp.modified, stamp.size) for stamp in stamps}
        found: dict[str, np.ndarray | None] = {}
        for key, modified, size, height, levels in self.connection.execute(
                "SELECT key, modified, size, height, levels FROM thumbnails"):
            if wanted.get(key) == (modified, size):
                found[key] = (None if height is None
                              else np.frombuffer(levels, dtype=np.uint8).reshape(height, -1))
        return found

    def put(self, stamp: FileStamp, value: np.ndarray | None) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO thumbnails VALUES (?, ?, ?, ?, ?, ?)",
            (fileKey(stamp.path), str(stamp.path), stamp.modified, stamp.size,
             None if value is None else value.shape[0],
             None if value is None else value.tobytes()))
