"""Tests for what a drop from File Explorer holds."""

from __future__ import annotations

from imageSearchWorkbench.services.droppedFiles import pictureAmong


def testOnlyASinglePictureFileIsTaken(tmp_path) -> None:
    picture, other, notes = (tmp_path / "Beach.JPG", tmp_path / "b.png", tmp_path / "notes.txt")
    for path in (picture, other, notes):
        path.write_bytes(b"x")

    assert pictureAmong([picture]) == picture  # the type, whatever its case
    assert pictureAmong([picture, other]) is None
    assert pictureAmong([notes]) is None
    assert pictureAmong([tmp_path]) is None  # a folder
    assert pictureAmong([tmp_path / "gone.jpg"]) is None
    assert pictureAmong([]) is None
