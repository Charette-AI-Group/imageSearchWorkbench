"""Tests for the search and thumbnail threads."""

from __future__ import annotations

from searchFixtures import makeImages, withFolder

from imagesSearchTool.services.searchWorkers import SearchWorker, ThumbnailWorker, loadThumbnail


def testAThumbnailFitsTheSizeAndKeepsItsShape(tmp_path) -> None:
    (path,) = makeImages(tmp_path, "wide.png", size=(400, 200))

    image = loadThumbnail(path, 100)

    assert (image.width(), image.height()) == (100, 50)


def testASmallImageIsNotBlownUp(tmp_path) -> None:
    (path,) = makeImages(tmp_path, "small.png", size=(40, 30))
    assert loadThumbnail(path, 100).size().toTuple() == (40, 30)


def testAFileThatIsNotAnImageGivesANullThumbnail(tmp_path) -> None:
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not an image")
    assert loadThumbnail(broken, 100).isNull()


def testTheSearchWorkerReportsTheOutcome(qtbot, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png")
    worker = SearchWorker(withFolder(tmp_path))

    with qtbot.waitSignal(worker.searchFinished, timeout=5000) as result:
        worker.start()
    worker.wait(5000)

    assert result.args[0].images == images


def testTheThumbnailWorkerReportsEachImageByIndex(qtbot, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png")
    worker = ThumbnailWorker(images, 64)
    seen: list[int] = []
    worker.thumbnailReady.connect(lambda index, image: seen.append(index))

    with qtbot.waitSignal(worker.finished, timeout=5000):
        worker.start()
    qtbot.waitUntil(lambda: seen == [0, 1], timeout=5000)


def testAStoppedThumbnailWorkerReportsNothing(qtbot, tmp_path) -> None:
    worker = ThumbnailWorker(makeImages(tmp_path, "a.png"), 64)
    seen: list[int] = []
    worker.thumbnailReady.connect(lambda index, image: seen.append(index))
    worker.requestStop()

    with qtbot.waitSignal(worker.finished, timeout=5000):
        worker.start()
    qtbot.wait(20)
    assert seen == []
