"""Tests for the search thread and the on-demand thumbnail loader."""

from __future__ import annotations

from searchFixtures import likeSearch, makeImages, makePicture, saveCopy, withFolder

from imageSearchWorkbench.services.searchWorkers import SearchWorker, ThumbnailLoader, loadThumbnail


def testAThumbnailFitsTheSizeAndKeepsItsShape(tmp_path) -> None:
    (path,) = makeImages(tmp_path, "wide.png", size=(400, 200))

    image = loadThumbnail(path, 100)

    assert (image.width(), image.height()) == (100, 50)


def testAThumbnailFitsAWideFrameByItsTighterSide(tmp_path) -> None:
    """A full-width feed frame is wider than tall; a portrait picture fits its height."""
    (path,) = makeImages(tmp_path, "tall.png", size=(300, 600))

    image = loadThumbnail(path, 400, 300)

    assert (image.width(), image.height()) == (150, 300)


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
    assert result.args[0].fileSizes == {}  # sizes only come with a search by what images show


def testASearchByWhatImagesShowGivesEachImagesSize(qtbot, tmp_path) -> None:
    picture = makePicture(tmp_path / "picture.jpg", seed=1)
    copy = saveCopy(picture, tmp_path / "folder" / "copy.jpg", scale=0.5)
    worker = SearchWorker(likeSearch(tmp_path / "folder", picture))

    with qtbot.waitSignal(worker.searchFinished, timeout=5000) as result:
        worker.start()
    worker.wait(5000)

    assert result.args[0].images == [copy]
    assert result.args[0].fileSizes == {copy: copy.stat().st_size}


def startLoader(qtbot, images) -> tuple[ThumbnailLoader, list[tuple]]:
    loader = ThumbnailLoader(images)
    seen: list[tuple] = []
    loader.thumbnailReady.connect(
        lambda index, width, height, image: seen.append((index, width, height, image.width()))
    )
    loader.start()
    return loader, seen


def stopLoader(qtbot, loader: ThumbnailLoader) -> None:
    with qtbot.waitSignal(loader.finished, timeout=5000):
        loader.requestStop()


def testTheLoaderReadsOnlyWhatIsAskedAtTheSizeAsked(qtbot, tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png", "c.png", size=(200, 150))
    loader, seen = startLoader(qtbot, images)

    loader.want([2, 0], 100, 75)

    qtbot.waitUntil(lambda: len(seen) == 2, timeout=5000)
    assert seen == [(2, 100, 75, 100), (0, 100, 75, 100)]  # in the order asked
    stopLoader(qtbot, loader)


def testALaterRequestReplacesWhatWasStillWaiting(qtbot, tmp_path) -> None:
    """Scrolling quickly must not queue up the pictures scrolled past."""
    images = makeImages(tmp_path, "a.png", "b.png", "c.png")
    loader = ThumbnailLoader(images)  # not started, so nothing is taken yet

    loader.want([0, 1], 50, 50)
    loader.want([2], 50, 50)

    assert loader.pending == [(2, 50, 50)]


def testRowsOutsideTheListAreIgnored(qtbot, tmp_path) -> None:
    loader = ThumbnailLoader(makeImages(tmp_path, "a.png"))
    loader.want([-1, 0, 7], 50, 50)
    assert loader.pending == [(0, 50, 50)]


def testTheLoaderWaitsForWorkAndStopsWhenAsked(qtbot, tmp_path) -> None:
    loader, seen = startLoader(qtbot, makeImages(tmp_path, "a.png"))
    qtbot.wait(50)
    assert loader.isRunning() and seen == []  # idle, waiting

    stopLoader(qtbot, loader)

    assert loader.isFinished()
