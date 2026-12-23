"""Tests for where each button's file dialog opens."""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench.services import browseFolderService as service


@pytest.fixture
def pictures(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "Pictures"
    folder.mkdir()
    monkeypatch.setattr(service, "picturesFolder", lambda: folder)
    return folder


def testEachButtonKeepsAFolderOfItsOwn(tmp_path, pictures) -> None:
    archive, scans = tmp_path / "archive", tmp_path / "scans"
    archive.mkdir()
    scans.mkdir()
    service.remember(service.searchFoldersKey, archive)
    assert service.startFor(service.pictureKey) == pictures  # not the other button's

    service.remember(service.pictureKey, scans)
    assert service.startFor(service.searchFoldersKey) == archive
    assert service.startFor(service.pictureKey) == scans


def testWhereItWasLastUsedComesBeforeTheOtherChoice(tmp_path, pictures) -> None:
    listed, last = tmp_path / "listed", tmp_path / "last"
    listed.mkdir()
    last.mkdir()
    assert service.startFor(service.searchFoldersKey, listed) == listed
    service.remember(service.searchFoldersKey, last)
    assert service.startFor(service.searchFoldersKey, listed) == last


def testAFolderGoneSinceOpensAtItsClosestParent(tmp_path, pictures) -> None:
    service.remember(service.pictureKey, tmp_path / "gone" / "deeper")
    assert service.startFor(service.pictureKey) == tmp_path


def testADriveThatIsNotThereGivesTheNextChoice(tmp_path, pictures, monkeypatch) -> None:
    unplugged = tmp_path / "unplugged"
    find = service.nearestExistingFolder
    monkeypatch.setattr(service, "nearestExistingFolder",
                        lambda folder: None if folder == unplugged else find(folder))
    service.remember(service.searchFoldersKey, unplugged)
    assert service.startFor(service.searchFoldersKey, tmp_path) == tmp_path
    assert service.startFor(service.searchFoldersKey) == pictures


def testThePicturesFolderIsNamed() -> None:
    assert service.picturesFolder().is_absolute()
