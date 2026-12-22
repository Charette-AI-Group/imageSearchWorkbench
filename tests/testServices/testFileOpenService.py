"""Tests for handing an image to Windows: its viewer, or File Explorer."""

from __future__ import annotations

import sys

import pytest

from imageSearchWorkbench.services import fileOpenService
from imageSearchWorkbench.services.fileOpenService import OpenFailure


@pytest.fixture
def selected(monkeypatch) -> list[str]:
    """The files File Explorer was asked to select, instead of asking it."""
    calls: list[str] = []
    monkeypatch.setattr(fileOpenService, "selectInExplorer", calls.append)
    return calls


def testFileExplorerOpensTheFolderWithTheImageSelected(selected, tmp_path) -> None:
    image = tmp_path / "Louise, François 1998.jpg"  # a comma and an accent, whole
    image.write_bytes(b"x")

    said = fileOpenService.showInFileExplorer(image)

    assert selected == [str(image)]
    assert said == "Opened the location of Louise, François 1998.jpg in File Explorer."


def testAnImageGoneIsNotLookedForInFileExplorer(selected, tmp_path) -> None:
    with pytest.raises(OpenFailure, match="no longer there"):
        fileOpenService.showInFileExplorer(tmp_path / "deleted.jpg")
    assert selected == []


def testFileExplorerThatWillNotStartSaysWhy(monkeypatch, tmp_path) -> None:
    image = tmp_path / "a.jpg"
    image.write_bytes(b"x")

    def refuse(path: str) -> None:
        raise OSError("The system cannot find the file specified")

    monkeypatch.setattr(fileOpenService, "selectInExplorer", refuse)

    with pytest.raises(OpenFailure) as failure:
        fileOpenService.showInFileExplorer(image)
    assert str(image) in str(failure.value)
    assert "cannot find the file specified" in str(failure.value)


def testAnImageGoneIsNotOpenedInTheViewer(tmp_path) -> None:
    with pytest.raises(OpenFailure, match="Run the search again"):
        fileOpenService.openInViewer(tmp_path / "deleted.jpg")


@pytest.mark.skipif(sys.platform != "win32", reason="the shell is part of Windows")
def testTheShellIsAskedForTheFileAndOneMissingIsAnError(tmp_path) -> None:
    """The real call, short of opening a window: Windows has no name for a missing file."""
    with pytest.raises(OSError, match="could not find the image"):
        fileOpenService.selectInExplorer(str(tmp_path / "missing.jpg"))
