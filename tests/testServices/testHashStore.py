"""Tests for keeping perceptual hashes between searches."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.services.duplicates.hashStore import HashStore
from imageSearchWorkbench.services.duplicates.perceptualHash import PictureHash


def testHashesComeBackForTheVeryFilesTheyWereReadFrom(tmp_path) -> None:
    store = HashStore(tmp_path / "hashes.sqlite")
    high = FileStamp(Path("C:/photos/a.jpg"), 100.0, 2000)
    broken = FileStamp(Path("C:/photos/b.jpg"), 100.0, 10)
    changed = FileStamp(Path("C:/photos/c.jpg"), 100.0, 3000)
    store.put(high, PictureHash((1 << 63) | 5, 0xFF8000))  # the top bit set: past SQLite's range
    store.put(broken, None)
    store.put(changed, PictureHash(7, 0))
    store.close()

    again = HashStore(tmp_path / "hashes.sqlite")
    edited = FileStamp(changed.path, 200.0, 3000)
    known = again.known([high, broken, edited])
    again.close()

    assert list(known.values()) == [PictureHash((1 << 63) | 5, 0xFF8000), None]
    assert len(known) == 2  # the edited file is read again
