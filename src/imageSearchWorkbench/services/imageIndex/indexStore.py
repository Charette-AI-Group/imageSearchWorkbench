"""Keeping image descriptions on disk: one SQLite file per model.

An image is described once and kept with its file's modified time and size;
when either changes, the description no longer counts and the image is
described again. A file that cannot be read as a picture is noted the same
way, so it is not tried at every run - only once it changes.

Vectors are kept as float16 (half the room, and more than precise enough to
compare), tile boxes as float32. A connection belongs to the thread that made
it, so each worker opens its own store. The counting and describing threads
may open theirs at the same moment, so setting the file up is done by one at a
time: turning on WAL needs the file to itself, and fails rather than waits.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from imageSearchWorkbench.models.imageIndex import FileStamp, IndexCoverage
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey

schemaVersion = 1
busySeconds = 30.0  # how long a write waits for another (a second copy of the app)
setupLock = threading.Lock()

schema = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS images (
    key TEXT PRIMARY KEY,       -- the path as Windows compares it
    path TEXT NOT NULL,
    modified REAL NOT NULL,
    size INTEGER NOT NULL,
    tileCount INTEGER NOT NULL,
    boxes BLOB NOT NULL,        -- float32, tileCount x 4: left, top, right, bottom
    vectors BLOB NOT NULL,      -- float16, tileCount x dimensions, each of length 1
    describedAt REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS unreadable (
    key TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    modified REAL NOT NULL,
    size INTEGER NOT NULL,
    reason TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Description:
    boxes: np.ndarray  # tiles x 4
    vectors: np.ndarray  # tiles x dimensions


def indexPath(indexDir: Path, modelId: str) -> Path:
    return indexDir / f"{modelId}.sqlite"


class IndexStore:
    def __init__(self, databasePath: Path) -> None:
        databasePath.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(databasePath), timeout=busySeconds)
        with setupLock:
            # Readers (the coverage count) do not wait for the writer, nor it for them.
            self.connection.execute("PRAGMA journal_mode=WAL")
            self.connection.executescript(schema)
            self.connection.execute("INSERT OR IGNORE INTO meta VALUES ('schemaVersion', ?)",
                                    (str(schemaVersion),))
            self.connection.commit()

    def close(self) -> None:
        self.connection.commit()
        self.connection.close()

    def save(self) -> None:
        self.connection.commit()

    def stampsIn(self, table: str) -> dict[str, tuple[float, int]]:
        rows = self.connection.execute(f"SELECT key, modified, size FROM {table}")
        return {key: (modified, size) for key, modified, size in rows}

    def sortOut(self, stamps: list[FileStamp]) -> tuple[list[FileStamp], int, int]:
        """(the images still to describe, how many are described, how many are unreadable).

        An image counts as described, or as unreadable, only for the very file
        it was noted for: the same modified time and size.
        """
        described = self.stampsIn("images")
        unreadable = self.stampsIn("unreadable")
        toDo: list[FileStamp] = []
        describedCount = unreadableCount = 0
        for stamp in stamps:
            key, now = fileKey(stamp.path), (stamp.modified, stamp.size)
            if described.get(key) == now:
                describedCount += 1
            elif unreadable.get(key) == now:
                unreadableCount += 1
            else:
                toDo.append(stamp)
        return toDo, describedCount, unreadableCount

    def coverage(self, stamps: list[FileStamp]) -> IndexCoverage:
        _toDo, described, unreadable = self.sortOut(stamps)
        return IndexCoverage(len(stamps), described, unreadable)

    def put(self, stamp: FileStamp, boxes: np.ndarray, vectors: np.ndarray) -> None:
        key = fileKey(stamp.path)
        self.connection.execute(
            "INSERT OR REPLACE INTO images VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (key, str(stamp.path), stamp.modified, stamp.size, len(boxes),
             np.asarray(boxes, dtype=np.float32).tobytes(),
             np.asarray(vectors, dtype=np.float16).tobytes(), time.time()))
        self.connection.execute("DELETE FROM unreadable WHERE key = ?", (key,))

    def putUnreadable(self, stamp: FileStamp, reason: str) -> None:
        key = fileKey(stamp.path)
        self.connection.execute("INSERT OR REPLACE INTO unreadable VALUES (?, ?, ?, ?, ?)",
                                (key, str(stamp.path), stamp.modified, stamp.size, reason))
        self.connection.execute("DELETE FROM images WHERE key = ?", (key,))

    def wholePictureVectors(self, stamps: list[FileStamp]) -> tuple[dict[str, np.ndarray], int]:
        """(the whole picture's vector of each of these very files described, by fileKey,
        how many of them are unreadable).

        Only the first vector of each is read: it is the whole picture's.
        """
        rows = self.connection.execute(
            "SELECT key, modified, size, substr(vectors, 1, length(vectors) / tileCount)"
            " FROM images")
        described = {key: ((modified, size), whole) for key, modified, size, whole in rows}
        unreadable = self.stampsIn("unreadable")
        vectors: dict[str, np.ndarray] = {}
        unreadableCount = 0
        for stamp in stamps:
            key, now = fileKey(stamp.path), (stamp.modified, stamp.size)
            entry = described.get(key)
            if entry is not None and entry[0] == now:
                vectors[key] = np.frombuffer(entry[1], dtype=np.float16).astype(np.float32)
            elif unreadable.get(key) == now:
                unreadableCount += 1
        return vectors, unreadableCount

    def bestPartScores(self, stamps: list[FileStamp],
                       vector: np.ndarray) -> tuple[dict[str, float], int]:
        """(how well the best part of each of these very files indexed matches `vector`,
        by fileKey, how many of them are unreadable).

        A part is the whole picture or one of its tiles, so something filling only
        part of a picture counts as much as a picture full of it. Rows are read one
        at a time, so the index never has to fit in memory.
        """
        wanted = {fileKey(stamp.path): (stamp.modified, stamp.size) for stamp in stamps}
        target = np.asarray(vector, dtype=np.float32)
        scores: dict[str, float] = {}
        rows = self.connection.execute("SELECT key, modified, size, tileCount, vectors FROM images")
        for key, modified, size, tileCount, vectors in rows:
            if wanted.get(key) == (modified, size):
                parts = np.frombuffer(vectors, dtype=np.float16).reshape(tileCount, -1)
                scores[key] = float((parts.astype(np.float32) @ target).max())
        unreadable = self.stampsIn("unreadable")
        unreadableCount = sum(1 for key, now in wanted.items()
                              if key not in scores and unreadable.get(key) == now)
        return scores, unreadableCount

    def description(self, path: Path) -> Description | None:
        row = self.connection.execute(
            "SELECT tileCount, boxes, vectors FROM images WHERE key = ?",
            (fileKey(path),)).fetchone()
        if row is None:
            return None
        tileCount, boxes, vectors = row
        return Description(np.frombuffer(boxes, dtype=np.float32).reshape(tileCount, 4),
                           np.frombuffer(vectors, dtype=np.float16).reshape(tileCount, -1))
