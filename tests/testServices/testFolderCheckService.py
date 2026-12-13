"""Tests for checking whether the saved search folders still exist."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.services import folderCheckService
from imageSearchWorkbench.services.folderCheckService import FolderCheckWorker


def testOnlyTheMissingFoldersAreReportedInOrder(tmp_path) -> None:
    there = tmp_path / "there"
    there.mkdir()
    goneA, goneB = tmp_path / "goneA", tmp_path / "goneB"

    assert folderCheckService.missingFolders([goneB, there, goneA]) == [goneB, goneA]


def testAFileIsNotAFolder(tmp_path) -> None:
    aFile = tmp_path / "image.jpg"
    aFile.write_bytes(b"")
    assert folderCheckService.missingFolders([aFile]) == [aFile]


def testAFolderThatCannotBeCheckedCountsAsMissing(monkeypatch) -> None:
    """An unreachable share raises rather than answering; that must not end the check."""
    def unreachable(self) -> bool:
        raise OSError("The network path was not found")

    monkeypatch.setattr(Path, "is_dir", unreachable)
    assert folderCheckService.missingFolders([Path(r"\\server\gone")]) == [Path(r"\\server\gone")]


def testTheStatusLineSaysWhatWasFound() -> None:
    describe = folderCheckService.describeCheck
    assert describe(1, 0) == "The saved search folder was found."
    assert describe(3, 0) == "All 3 saved search folders were found."
    assert describe(3, 1).startswith("1 saved search folder no longer exists.")
    assert describe(3, 2).startswith("2 saved search folders no longer exist.")
    assert "marked in the Search Folders list" in describe(3, 2)


def testTheWorkerReportsFromItsOwnThread(qtbot, tmp_path) -> None:
    gone = tmp_path / "gone"
    worker = FolderCheckWorker([tmp_path, gone])

    with qtbot.waitSignal(worker.checked, timeout=5000) as result:
        worker.start()
    worker.wait(5000)

    assert result.args == [[gone]]


def testTheNearestExistingFolderIsTheFolderItselfWhenThere(tmp_path) -> None:
    assert folderCheckService.nearestExistingFolder(tmp_path) == tmp_path


def testAGoneFolderLeadsToItsClosestParentThatExists(tmp_path) -> None:
    gone = tmp_path / "gone" / "deeper"
    assert folderCheckService.nearestExistingFolder(gone) == tmp_path


def testNoExistingParentAtAllGivesNone(monkeypatch) -> None:
    monkeypatch.setattr(folderCheckService, "folderExists", lambda folder: False)
    assert folderCheckService.nearestExistingFolder(Path(r"Q:\nowhere")) is None
