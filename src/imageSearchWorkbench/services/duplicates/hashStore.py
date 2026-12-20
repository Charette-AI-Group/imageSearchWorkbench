"""Keeping perceptual hashes on disk, so a second Duplicates search need not read pictures.

Like the image index, a hash is kept with its file's modified time and size,
and counts only while both are unchanged. A file that cannot be read as a
picture is kept too, with no hash, so it is not tried at every search.
SQLite stores signed 64-bit integers, so a hash is kept shifted into that
range and shifted back when read.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.services.duplicates.perceptualHash import PictureHash
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey

storeFileName = "perceptualHashes.sqlite"  # beside the image index
busySeconds = 30.0
signShift = 1 << 63

schema = """
CREATE TABLE IF NOT EXISTS hashes (
    key TEXT PRIMARY KEY,       -- the path as Windows compares it
    path TEXT NOT NULL,
    modified REAL NOT NULL,
    size INTEGER NOT NULL,
    shape INTEGER,              -- NULL: not readable as a picture
    colour INTEGER
);
"""

unreadable = None  # what `known` gives for a file that is not a picture


class HashStore:
    def __init__(self, databasePath: Path) -> None:
        databasePath.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(databasePath), timeout=busySeconds)
        self.connection.executescript(schema)

    def close(self) -> None:
        self.connection.commit()
        self.connection.close()

    def save(self) -> None:
        self.connection.commit()

    def known(self, stamps: list[FileStamp]) -> dict[str, PictureHash | None]:
        """The hashes kept for these very files, by fileKey; None for a file not a picture."""
        rows = self.connection.execute("SELECT key, modified, size, shape, colour FROM hashes")
        kept = {key: ((modified, size), shape, colour)
                for key, modified, size, shape, colour in rows}
        found: dict[str, PictureHash | None] = {}
        for stamp in stamps:
            key = fileKey(stamp.path)
            entry = kept.get(key)
            if entry is not None and entry[0] == (stamp.modified, stamp.size):
                _stamp, shape, colour = entry
                found[key] = None if shape is None else PictureHash(shape + signShift, colour)
        return found

    def put(self, stamp: FileStamp, value: PictureHash | None) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO hashes VALUES (?, ?, ?, ?, ?, ?)",
            (fileKey(stamp.path), str(stamp.path), stamp.modified, stamp.size,
             None if value is None else value.shape - signShift,
             None if value is None else value.colour))
