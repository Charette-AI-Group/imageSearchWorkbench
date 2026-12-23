"""Tests that Add Folders... and Choose Image... each open where that button was last used."""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench.ui.searchParameters import similarityPanel
from imageSearchWorkbench.ui.searchParameters.searchParametersView import SearchParametersView


class Dialogs:
    """Stands in for both file dialogs: where each was asked to open, and what it answers."""

    def __init__(self) -> None:
        self.openedAt: list[Path] = []
        self.folders: list[Path] = []
        self.picture: Path | None = None

    def chooseFolders(self, _title: str, start: Path) -> list[Path]:
        self.openedAt.append(start)
        return self.folders

    def getOpenFileName(self, _parent, _title: str, start: str, _filter: str) -> tuple[str, str]:
        self.openedAt.append(Path(start))
        return str(self.picture or ""), ""


@pytest.fixture
def dialogs(monkeypatch) -> Dialogs:
    dialogs = Dialogs()
    monkeypatch.setattr(similarityPanel, "QFileDialog", dialogs)
    return dialogs


@pytest.fixture
def places(tmp_path) -> tuple[Path, Path]:
    """A folder of the archive, and a scan somewhere else."""
    year, scan = tmp_path / "archive" / "2011", tmp_path / "scans" / "Lucy.tif"
    year.mkdir(parents=True)
    scan.parent.mkdir()
    scan.touch()
    return year, scan


def makeView(qtbot, monkeypatch, dialogs) -> SearchParametersView:
    view = SearchParametersView()
    qtbot.addWidget(view)
    monkeypatch.setattr(view.folderSection, "chooseFolders", dialogs.chooseFolders)
    return view


def testEachButtonOpensWhereItWasLastUsedEvenAfterARestart(
        qtbot, monkeypatch, dialogs, places) -> None:
    year, scan = places
    view = makeView(qtbot, monkeypatch, dialogs)
    panel = view.lookForSection.similarityPanel
    dialogs.folders, dialogs.picture = [year], scan
    view.folderSection.onAddFolder()
    panel.onBrowseReference()

    view.folderSection.clearFolders()  # nothing listed and nothing in the box to go by
    panel.referenceEdit.clear()
    dialogs.openedAt.clear()
    view.folderSection.onAddFolder()
    panel.referenceEdit.clear()
    panel.onBrowseReference()
    assert dialogs.openedAt == [year.parent, scan.parent]

    dialogs.openedAt.clear()
    again = makeView(qtbot, monkeypatch, dialogs)
    again.folderSection.onAddFolder()
    again.lookForSection.similarityPanel.referenceEdit.clear()
    again.lookForSection.similarityPanel.onBrowseReference()
    assert dialogs.openedAt == [year.parent, scan.parent]


def testAPictureFromTheResultsDoesNotMoveChooseImage(
        qtbot, monkeypatch, dialogs, places) -> None:
    year, scan = places
    view = makeView(qtbot, monkeypatch, dialogs)
    panel = view.lookForSection.similarityPanel
    dialogs.picture = scan
    panel.onBrowseReference()
    panel.setPicture(year / "Raptor 24.jpg")  # as Find Copies of This Image does
    dialogs.openedAt.clear()

    panel.onBrowseReference()
    assert dialogs.openedAt == [scan.parent]
    panel.onBrowseReference()  # the scan is in the box again, so it is selected
    assert dialogs.openedAt[-1] == scan


def testCancellingKeepsWhereItWas(qtbot, monkeypatch, dialogs, places) -> None:
    year, _ = places
    view = makeView(qtbot, monkeypatch, dialogs)
    section = view.folderSection
    dialogs.folders = [year]
    section.onAddFolder()
    dialogs.folders = []
    section.onAddFolder()
    section.onAddFolder()
    assert dialogs.openedAt[1:] == [year.parent, year.parent]
    assert section.folders() == [year]


def testTheFirstTimeTheyGoByWhatTheFormHolds(qtbot, monkeypatch, dialogs, places) -> None:
    year, scan = places
    view = makeView(qtbot, monkeypatch, dialogs)
    view.folderSection.addFolders([year])
    view.lookForSection.similarityPanel.setPicture(scan)
    view.folderSection.onAddFolder()
    view.lookForSection.similarityPanel.onBrowseReference()
    assert dialogs.openedAt == [year.parent, scan]
