"""Tests for counting the image files in each search folder."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.folderImageCount import CountCriteria, FolderImageCount
from imageSearchWorkbench.services.folderCountService import (
    FolderCounter,
    countImages,
    describeCount,
    explainCount,
)

everyType = ("jpg", "png", "tif", "bmp")


def criteria(includeSubfolders: bool = True, extensions=everyType) -> CountCriteria:
    return CountCriteria(includeSubfolders, tuple(extensions))


def makeFiles(folder: Path, *names: str) -> None:
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")


def testFilesAreCountedByTypeWhateverTheirCase(tmp_path) -> None:
    makeFiles(tmp_path, "a.jpg", "b.JPG", "c.png", "notes.txt", "noExtension")

    count = countImages(tmp_path, criteria())

    assert count.byType == {"jpg": 2, "png": 1}
    assert count.total == 3 and count.found and count.complete


def testSubfoldersCountOnlyWhenIncluded(tmp_path) -> None:
    makeFiles(tmp_path, "top.jpg", "1991/beach.jpg", "1991/deeper/city.tif")

    assert countImages(tmp_path, criteria(True)).byType == {"jpg": 2, "tif": 1}
    assert countImages(tmp_path, criteria(False)).byType == {"jpg": 1}


def testOnlyTheListedFileTypesCount(tmp_path) -> None:
    makeFiles(tmp_path, "a.jpg", "b.png", "c.heic")
    assert countImages(tmp_path, criteria(extensions=("png",))).byType == {"png": 1}


def testAMissingFolderIsSaidToBeNotFound(tmp_path) -> None:
    count = countImages(tmp_path / "unplugged", criteria())
    assert not count.found
    assert describeCount(count) == "Not found"
    assert explainCount(count) == "This folder was not found."


def testCountingCanBeStoppedAndSaysSo(tmp_path) -> None:
    makeFiles(tmp_path, "a.jpg", "b.jpg")
    assert not countImages(tmp_path, criteria(), shouldStop=lambda: True).complete


def testTheShortFormPutsTheMostNumerousTypeFirst(tmp_path) -> None:
    count = FolderImageCount(tmp_path, criteria(), {"bmp": 3, "jpg": 1200, "tif": 5})
    assert describeCount(count) == "1,200 jpg, 5 tif, 3 bmp"


def testAFolderWithNoImagesSaysNone(tmp_path) -> None:
    count = FolderImageCount(tmp_path, criteria(extensions=("jpg", "png")))
    assert describeCount(count) == "None"
    assert "No image files" in explainCount(count) and "jpg, png" in explainCount(count)


def testTheLongFormSaysWhereItCountedAndWhatItMissed(tmp_path) -> None:
    count = FolderImageCount(tmp_path, criteria(False), {"jpg": 1}, unreadableFolders=2)
    text = explainCount(count)
    assert text.startswith("1 image file in this folder (subfolders not included): 1 jpg.")
    assert "2 folders could not be read" in text


# ------------------------------------------------------- FolderCounter --


def makeCounter(qtbot, request) -> FolderCounter:
    counter = FolderCounter()
    request.addfinalizer(lambda: counter.shutDown(5000))
    return counter


def testTheCounterCountsInTheBackgroundAndKeepsTheResult(qtbot, request, tmp_path) -> None:
    makeFiles(tmp_path, "a.jpg")
    counter = makeCounter(qtbot, request)

    with qtbot.waitSignal(counter.counted) as signal:
        assert counter.want([tmp_path], criteria()) == [tmp_path]

    assert signal.args[0].byType == {"jpg": 1}
    assert counter.resultFor(tmp_path).byType == {"jpg": 1}
    assert counter.want([tmp_path], criteria()) == []  # counted already


def testNewCriteriaMeanCountingAgain(qtbot, request, tmp_path) -> None:
    makeFiles(tmp_path, "a.jpg", "sub/b.jpg")
    counter = makeCounter(qtbot, request)
    with qtbot.waitSignal(counter.counted):
        counter.want([tmp_path], criteria(True))

    with qtbot.waitSignal(counter.counted) as signal:
        assert counter.want([tmp_path], criteria(False)) == [tmp_path]

    assert signal.args[0].total == 1
    assert counter.resultFor(tmp_path).criteria == criteria(False)


def testCountsForOldCriteriaAreNotReported(qtbot, request, tmp_path) -> None:
    counter = makeCounter(qtbot, request)
    counter.criteria = criteria(False)
    reported: list = []
    counter.counted.connect(reported.append)

    counter.onCounted(FolderImageCount(tmp_path, criteria(True), {"jpg": 1}))

    assert reported == [] and counter.resultFor(tmp_path) is None


def testShuttingDownEndsTheThreads(qtbot, request, tmp_path) -> None:
    makeFiles(tmp_path, *(f"{number}.jpg" for number in range(50)))
    counter = makeCounter(qtbot, request)
    counter.want([tmp_path, tmp_path / "other"], criteria())

    counter.shutDown(5000)

    assert all(worker.isFinished() for worker in counter.retired)


def testAnImageDeletedIsOneFewerWhereItWasWithoutCountingAgain(qtbot, request, tmp_path) -> None:
    makeFiles(tmp_path / "A", "a.jpg", "b.png")
    makeFiles(tmp_path / "B", "c.jpg")
    counter = makeCounter(qtbot, request)
    counter.want([tmp_path, tmp_path / "A", tmp_path / "B"], criteria())
    qtbot.waitUntil(lambda: len(counter.results) == 3, timeout=5000)

    counter.imageDeleted(tmp_path / "A" / "b.png")

    assert [counter.resultFor(folder).byType for folder in (
        tmp_path, tmp_path / "A", tmp_path / "B")] == [{"jpg": 2}, {"jpg": 1}, {"jpg": 1}]
