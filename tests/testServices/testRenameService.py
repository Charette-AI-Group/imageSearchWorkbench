"""Tests for renaming image files, and for running slow calls in the background."""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.services.renameService import (
    checkName,
    describeRenameError,
    namesInFolder,
    renameFile,
    splitName,
)


def files(folder: Path, *names: str) -> list[Path]:
    paths = [folder / name for name in names]
    for path in paths:
        path.write_bytes(b"picture")
    return paths


# ---------------------------------------------------------------- names --


def testOnlyTheNamePartIsEdited() -> None:
    assert splitName(Path("D:/photos/IMG_2041.jpg")) == ("IMG_2041", ".jpg")
    assert splitName(Path("D:/photos/trip.2019.tif")) == ("trip.2019", ".tif")


def testAFreeNameIsFine() -> None:
    assert checkName("Beach", ".jpg", "IMG_1.jpg", frozenset({"img_1.jpg"})) == ""


def testANameTakenInTheFolderIsSaid() -> None:
    taken = frozenset({"img_1.jpg", "beach.jpg"})
    assert checkName("Beach", ".jpg", "IMG_1.jpg", taken) == (
        "Beach.jpg already exists in this folder.")


def testTheSameNameOtherTypeIsNotTaken() -> None:
    """beach.png is another name than beach.jpg: the extension is part of it."""
    assert checkName("beach", ".jpg", "IMG_1.jpg", frozenset({"beach.png"})) == ""


def testTheFilesOwnNameIsNotACollisionNotEvenInAnotherCase() -> None:
    names = frozenset({"img_1.jpg"})
    assert checkName("IMG_1", ".jpg", "IMG_1.jpg", names) == ""
    assert checkName("img_1", ".jpg", "IMG_1.jpg", names) == ""


def testWhileTheFolderIsUnreadNoCollisionIsClaimed() -> None:
    assert checkName("Beach", ".jpg", "IMG_1.jpg", None) == ""


@pytest.mark.parametrize(("stem", "expected"), [
    ("", "Type a name."),
    ("   ", "Type a name."),
    ("a/b", "A file name cannot contain /"),
    ('what?"', 'A file name cannot contain ? "'),
    ("CON", "CON is a name Windows keeps for itself."),
    ("lpt1.backup", "lpt1.backup is a name Windows keeps for itself."),
])
def testNamesWindowsRefusesAreSaid(stem: str, expected: str) -> None:
    assert checkName(stem, ".jpg", "IMG_1.jpg", frozenset()) == expected


def testANameWithoutExtensionCannotEndWithADot() -> None:
    assert checkName("notes.", "", "notes", frozenset()) == (
        "A file name cannot end with a space or a dot.")


def testATooLongNameSaysByHowMuch() -> None:
    assert checkName("x" * 260, ".jpg", "a.jpg", frozenset()) == (
        "That name is 9 characters too long.")


def testTheFolderNamesAreReadCasefolded(tmp_path) -> None:
    files(tmp_path, "IMG_1.JPG", "Beach.jpg")
    assert namesInFolder(tmp_path) == frozenset({"img_1.jpg", "beach.jpg"})


# --------------------------------------------------------------- rename --


def testRenamingKeepsTheExtension(tmp_path) -> None:
    (path,) = files(tmp_path, "IMG_1.jpg")

    renamed = renameFile(path, "Beach 1999")

    assert renamed == tmp_path / "Beach 1999.jpg"
    assert renamed.read_bytes() == b"picture" and not path.exists()


def testRenamingNeverReplacesAnotherFile(tmp_path) -> None:
    path, other = files(tmp_path, "IMG_1.jpg", "Beach.jpg")
    other.write_bytes(b"keep me")

    with pytest.raises(FileExistsError):
        renameFile(path, "Beach")

    assert other.read_bytes() == b"keep me" and path.exists()


def testChangingOnlyTheCaseRenames(tmp_path) -> None:
    (path,) = files(tmp_path, "img_1.jpg")

    renamed = renameFile(path, "IMG_1")

    assert [entry.name for entry in tmp_path.iterdir()] == ["IMG_1.jpg"]
    assert renamed.name == "IMG_1.jpg"


def testTheSameNameIsNoRename(tmp_path) -> None:
    (path,) = files(tmp_path, "IMG_1.jpg")
    assert renameFile(path, "IMG_1") == path


def testABadNameIsRefusedBeforeTouchingTheFile(tmp_path) -> None:
    (path,) = files(tmp_path, "IMG_1.jpg")
    with pytest.raises(ValueError, match="cannot contain"):
        renameFile(path, "a:b")
    assert path.exists()


def testAFileGoneSinceTheSearchSaysSoAndWhatToDo(tmp_path) -> None:
    path = tmp_path / "gone.jpg"
    with pytest.raises(FileNotFoundError) as caught:
        renameFile(path, "found")
    message = describeRenameError(caught.value, path, "found")
    assert message.startswith("gone.jpg could not be renamed to found.jpg.")
    assert "no longer there" in message and "Run the search again" in message


def testATakenNameSaysToChooseAnother(tmp_path) -> None:
    error = FileExistsError("Beach.jpg already exists in this folder.")
    message = describeRenameError(error, tmp_path / "IMG_1.jpg", "Beach")
    assert "already exists" in message and "Choose another name." in message


# ------------------------------------------------------- TaskRunner --


@pytest.fixture
def runner():
    made = TaskRunner()
    yield made
    made.shutDown(5000)


def testATaskAnswersOnTheInterfaceThread(qtbot, runner) -> None:
    from PySide6.QtCore import QThread
    answers: list = []

    runner.run(lambda: 6 * 7, lambda result: answers.append((result, QThread.currentThread())))

    qtbot.waitUntil(lambda: bool(answers), timeout=5000)
    assert answers[0][0] == 42
    assert answers[0][1] is QThread.currentThread()  # the test runs on the interface thread


def testATaskThatFailsHandsBackItsError(qtbot, runner) -> None:
    errors: list = []

    def broken() -> None:
        raise PermissionError("in use")

    runner.run(broken, lambda result: None, errors.append)

    qtbot.waitUntil(lambda: bool(errors), timeout=5000)
    assert isinstance(errors[0], PermissionError)


def testAnAnswerForAWidgetThatIsGoneIsDropped(qtbot, runner) -> None:
    from PySide6.QtWidgets import QWidget
    owner = QWidget()
    answers: list = []
    runner.run(lambda: 1, answers.append, owner=owner)
    owner.deleteLater()
    qtbot.waitUntil(lambda: not runner.isBusy(), timeout=5000)
    assert answers == []


def testAFileHeldOpenForAMomentIsTriedAgain(tmp_path, monkeypatch) -> None:
    (path,) = files(tmp_path, "IMG_1.jpg")
    realRename = Path.rename
    refusals = [PermissionError("in use"), PermissionError("in use")]

    def busyAtFirst(self, target):
        if refusals:
            raise refusals.pop()
        return realRename(self, target)

    monkeypatch.setattr(Path, "rename", busyAtFirst)
    monkeypatch.setattr("imageSearchWorkbench.services.changeFile.fileChange.pauseSeconds", 0)

    assert renameFile(path, "Beach") == tmp_path / "Beach.jpg"
    assert (tmp_path / "Beach.jpg").exists()


def testAFileHeldOpenForGoodGivesUp(tmp_path, monkeypatch) -> None:
    (path,) = files(tmp_path, "IMG_1.jpg")

    def alwaysBusy(self, target):
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "rename", alwaysBusy)
    monkeypatch.setattr("imageSearchWorkbench.services.changeFile.fileChange.pauseSeconds", 0)

    with pytest.raises(PermissionError):
        renameFile(path, "Beach")
