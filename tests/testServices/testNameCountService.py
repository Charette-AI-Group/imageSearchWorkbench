"""Tests for counting the images File Name Contains keeps."""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services import nameCountService as service
from imageSearchWorkbench.services.nameCountService import NameCount, NameCounter


def touch(*paths: Path) -> None:
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")


def criteria(*folders: Path, subfolders: bool = True) -> FolderCriteria:
    return FolderCriteria(folders=list(folders), includeSubfolders=subfolders)


def testOnlyImageFilesAreListedEachOnce(tmp_path) -> None:
    touch(tmp_path / "Andy.jpg", tmp_path / "notes.txt", tmp_path / "trip" / "andie.PNG")
    # The subfolder listed as well must not list its images twice.
    names = service.listImageNames(criteria(tmp_path, tmp_path / "trip"))
    assert sorted(names) == ["Andy.jpg", "andie.PNG"]


def testSubfoldersAreLeftOutWhenAsked(tmp_path) -> None:
    touch(tmp_path / "Andy.jpg", tmp_path / "trip" / "andie.jpg")
    assert service.listImageNames(criteria(tmp_path, subfolders=False)) == ["Andy.jpg"]


def testListingCanBeStopped(tmp_path) -> None:
    touch(tmp_path / "Andy.jpg")
    assert service.listImageNames(criteria(tmp_path), shouldStop=lambda: True) is None


def testMatchesAreCountedAsTheSearchMatchesThem() -> None:
    names = ["Andy at the lake.jpg", "andie 2004.jpg", "Gray sky.jpg"]
    assert service.countMatches(names, "Andy;Andie") == 2
    assert service.countMatches(names, "Gr?y") == 1
    assert service.countMatches(names, "") == 3


@pytest.mark.parametrize(("count", "text"), [
    (NameCount("", 0, 1307), "Left empty: all 1,307 images"),
    (NameCount("Andy", 2, 1307), "Matches 2 of 1,307 images"),
    (NameCount("Andy", 0, 1307), "Matches none of 1,307 images"),
    (NameCount(".jpg", 1307, 1307), "Matches all 1,307 images"),
    (NameCount("Andy", 1, 1), "Matches all 1 image"),
    (NameCount("Andy", 0, 0), "No images in the search folders"),
])
def testTheCountReadsAsASentence(count, text) -> None:
    assert service.describeNameCount(count) == text


@pytest.fixture
def counter(qtbot):
    made = NameCounter()
    yield made
    made.shutDown(5000)


def waitForCount(qtbot, counter: NameCounter, folder: FolderCriteria, text: str) -> NameCount:
    with qtbot.waitSignal(counter.counted, timeout=5000) as counted:
        counter.want(folder, text)
    return counted.args[0]


def testTheCounterCountsOffTheInterfaceThread(qtbot, counter, tmp_path) -> None:
    touch(tmp_path / "Andy.jpg", tmp_path / "andie.jpg", tmp_path / "Gray.jpg")
    count = waitForCount(qtbot, counter, criteria(tmp_path), "Andy;Andie")
    assert count == NameCount("Andy;Andie", 2, 3)
    assert counter.totalFor(criteria(tmp_path)) == 3


def testANewTextReusesTheNamesListed(qtbot, counter, tmp_path, monkeypatch) -> None:
    touch(tmp_path / "Andy.jpg", tmp_path / "Gray.jpg")
    waitForCount(qtbot, counter, criteria(tmp_path), "Andy")
    listings: list[None] = []
    original = service.listImageNames
    monkeypatch.setattr(service, "listImageNames",
                        lambda *args: listings.append(None) or original(*args))

    assert waitForCount(qtbot, counter, criteria(tmp_path), "Gray").matched == 1
    assert listings == []


def testOtherFoldersAreListedAgain(qtbot, counter, tmp_path) -> None:
    touch(tmp_path / "a" / "Andy.jpg", tmp_path / "b" / "Andy.jpg", tmp_path / "b" / "x.jpg")
    assert waitForCount(qtbot, counter, criteria(tmp_path / "a"), "Andy").total == 1
    assert waitForCount(qtbot, counter, criteria(tmp_path / "b"), "Andy").total == 2
    assert counter.totalFor(criteria(tmp_path / "a")) is None


def testNamesListedLongAgoAreListedAgain(qtbot, counter, tmp_path, monkeypatch) -> None:
    """So a file added or renamed since is counted."""
    touch(tmp_path / "Andy.jpg")
    waitForCount(qtbot, counter, criteria(tmp_path), "Andy")
    touch(tmp_path / "Andy 2.jpg")
    monkeypatch.setattr(appConfig, "nameListLifetimeSeconds", 0.0)
    assert waitForCount(qtbot, counter, criteria(tmp_path), "And").matched == 2


def testATextTypedAsACountArrivesIsCountedToo(qtbot, counter, tmp_path) -> None:
    """The thread that counted is still ending then, and has nothing more to give."""
    touch(tmp_path / "Andy.jpg", tmp_path / "Gray.jpg", tmp_path / "Grey.jpg")
    counts: list[NameCount] = []

    def typeMore(count: NameCount) -> None:
        counts.append(count)
        if count.text == "Andy":
            counter.want(criteria(tmp_path), "Gr?y")

    counter.counted.connect(typeMore)
    counter.want(criteria(tmp_path), "Andy")

    qtbot.waitUntil(lambda: len(counts) == 2, timeout=5000)
    assert counts[1] == NameCount("Gr?y", 2, 3)


def testTheSameQuestionTwiceIsCountedOnce(qtbot, counter, tmp_path) -> None:
    touch(tmp_path / "Andy.jpg")
    waitForCount(qtbot, counter, criteria(tmp_path), "Andy")
    worker = counter.worker  # ended, or about to
    counter.want(criteria(tmp_path), "Andy")
    assert counter.worker is worker
    assert counter.lastCount == NameCount("Andy", 1, 1)


def testTypingWhileTheNamesAreListedCountsTheLatestText(qtbot, counter, tmp_path) -> None:
    touch(tmp_path / "Andy.jpg", tmp_path / "Gray.jpg", tmp_path / "Grey.jpg")
    counted: list[NameCount] = []
    counter.counted.connect(counted.append)

    counter.want(criteria(tmp_path), "Andy")
    counter.want(criteria(tmp_path), "Gr?y")  # before the first answer comes back

    qtbot.waitUntil(lambda: bool(counted) and counted[-1].text == "Gr?y", timeout=5000)
    assert counted[-1] == NameCount("Gr?y", 2, 3)
    qtbot.waitUntil(lambda: not counter.isCounting(), timeout=5000)


def testAnImageDeletedIsNotCountedAnyMore(qtbot, counter, tmp_path, monkeypatch) -> None:
    touch(tmp_path / "a.jpg", tmp_path / "b.jpg")
    waitForCount(qtbot, counter, criteria(tmp_path), "a")
    monkeypatch.setattr(service, "listImageNames", None)  # the names kept are enough

    with qtbot.waitSignal(counter.counted, timeout=5000) as counted:
        counter.imageDeleted(tmp_path / "a.jpg")

    assert counted.args == [NameCount("a", 0, 1)]
