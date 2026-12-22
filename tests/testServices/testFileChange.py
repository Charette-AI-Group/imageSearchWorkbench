"""Tests for changing a file safely, and for moving one to the Recycle Bin.

The Recycle Bin itself is stood in for: tests must not fill the user's.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench.services.changeFile import fileChange, recycleService
from imageSearchWorkbench.services.changeFile.fileChange import ChangeRefused, replaceContents
from imageSearchWorkbench.services.changeFile.recycleService import (
    describeRecycleError,
    recycleFile,
)


@pytest.fixture(autouse=True)
def noPause(monkeypatch) -> None:
    monkeypatch.setattr(fileChange, "pauseSeconds", 0)


@pytest.fixture
def image(tmp_path) -> Path:
    path = tmp_path / "a, é.jpg"
    path.write_bytes(b"before")
    return path


def testNewContentsTakeTheFilesPlace(image) -> None:
    replaceContents(image, b"after")
    assert image.read_bytes() == b"after"
    assert list(image.parent.iterdir()) == [image]


def testAFileInUseForGoodIsLeftAsItIs(image) -> None:
    with image.open("rb"):  # Windows will not have an open file replaced
        try:
            replaceContents(image, b"after")
        except PermissionError:
            assert image.read_bytes() == b"before"
    assert list(image.parent.iterdir()) == [image]


def testAFileInUseForAMomentIsTriedAgain(image, monkeypatch) -> None:
    realMove, refusals = fileChange.takePlaceOf, [PermissionError(), PermissionError()]

    def busyAtFirst(temporary: Path, path: Path) -> None:
        if refusals:
            raise refusals.pop()
        realMove(temporary, path)

    monkeypatch.setattr(fileChange, "takePlaceOf", busyAtFirst)
    replaceContents(image, b"after")
    assert image.read_bytes() == b"after"


def testAFileDeletedMeanwhileIsNotBroughtBack(image) -> None:
    folder = image.parent
    image.unlink()
    with pytest.raises(FileNotFoundError):
        replaceContents(image, b"after")
    assert list(folder.iterdir()) == []


# -------------------------------------------------------------- Recycle Bin --


def testTheFileIsSentToTheBin(image, recycled) -> None:
    recycleFile(image)
    assert recycled == [image]


def testWhereThereIsNoBinTheFileStaysAndTheReasonSaysSo(image, monkeypatch) -> None:
    monkeypatch.setattr(recycleService, "sendToBin", lambda path: False)
    monkeypatch.setattr(recycleService, "hasRecycleBin", lambda path: False)

    with pytest.raises(ChangeRefused) as refusal:
        recycleFile(image)

    message = describeRecycleError(refusal.value, image)
    assert message.startswith("a, é.jpg could not be moved to the Recycle Bin.")
    assert "has no Recycle Bin, so it was left where it is" in message
    assert image.exists()


def testAnImageOpenElsewhereSaysToCloseIt(image, monkeypatch) -> None:
    tries: list[Path] = []
    monkeypatch.setattr(recycleService, "sendToBin", lambda path: bool(tries.append(path)))
    monkeypatch.setattr(recycleService, "hasRecycleBin", lambda path: True)

    with pytest.raises(PermissionError) as caught:
        recycleFile(image)

    assert len(tries) == fileChange.attempts
    assert "open in another program" in describeRecycleError(caught.value, image)


def testAnImageAlreadyGoneSaysSo(tmp_path) -> None:
    with pytest.raises(FileNotFoundError) as caught:
        recycleFile(tmp_path / "gone.jpg")
    assert "no longer there" in describeRecycleError(caught.value, tmp_path / "gone.jpg")
