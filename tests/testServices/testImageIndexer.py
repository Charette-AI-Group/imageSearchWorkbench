"""Tests for the indexing job: describing, stopping, carrying on, and fetching the model."""

from __future__ import annotations

import dataclasses
import hashlib
import time

import numpy as np
import pytest
from indexFixtures import ColourEmbedder, makePicture

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import (
    IndexCoverage,
    IndexPhase,
    IndexProgress,
    ModelFile,
    TextModelFiles,
)
from imageSearchWorkbench.models.searchParameters import FolderCriteria
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.imageIndexer import ImageIndexer
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore


@pytest.fixture
def embedder() -> ColourEmbedder:
    return ColourEmbedder()


@pytest.fixture
def indexer(qtbot, embedder, monkeypatch):
    monkeypatch.setattr(modelFiles, "isInstalled", lambda model: True)
    made = ImageIndexer(makeEmbedder=lambda: embedder)
    yield made
    made.shutDown(5000)


def folderOf(*paths) -> FolderCriteria:
    return FolderCriteria(folders=list(paths))


def runToTheEnd(qtbot, indexer: ImageIndexer, folder: FolderCriteria) -> IndexProgress:
    with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
        indexer.describe(folder)
    return ended.args[0]


def coverageOf(qtbot, indexer: ImageIndexer, folder: FolderCriteria) -> IndexCoverage:
    with qtbot.waitSignal(indexer.coverageCounted, timeout=10000) as counted:
        indexer.countCoverage(folder)
    return counted.args[0]


def testEveryImageIsDescribedWholeAndInTiles(qtbot, indexer, tmp_path) -> None:
    red = makePicture(tmp_path / "red.png", "#ff0000")
    makePicture(tmp_path / "blue.png", "#0000ff")
    (tmp_path / "notes.txt").write_text("not an image type, so not counted")

    outcome = runToTheEnd(qtbot, indexer, folderOf(tmp_path))

    assert (outcome.phase, outcome.total, outcome.done, outcome.describedNow) == (
        IndexPhase.finished, 2, 2, 2)
    store = IndexStore(indexer.databasePath())
    description = store.description(red)
    store.close()
    assert description.vectors.shape == (1 + appConfig.indexTileGrid ** 2, 4)
    assert np.allclose(np.linalg.norm(description.vectors.astype(np.float32), axis=1), 1,
                       atol=1e-2)


def testAlikePicturesGetAlikeDescriptions(qtbot, indexer, tmp_path) -> None:
    paths = [makePicture(tmp_path / f"{name}.png", colour) for name, colour in
             (("red", "#ff0000"), ("darkRed", "#e00000"), ("blue", "#0000ff"))]
    runToTheEnd(qtbot, indexer, folderOf(tmp_path))
    store = IndexStore(indexer.databasePath())
    red, darkRed, blue = (store.description(path).vectors[0].astype(np.float32)
                          for path in paths)
    store.close()
    assert red @ darkRed > red @ blue


def testASecondRunDescribesOnlyWhatIsNewOrChanged(qtbot, indexer, embedder, tmp_path) -> None:
    makePicture(tmp_path / "a.png", "#ff0000")
    changed = makePicture(tmp_path / "b.png", "#00ff00")
    runToTheEnd(qtbot, indexer, folderOf(tmp_path))
    batches = embedder.batches

    assert runToTheEnd(qtbot, indexer, folderOf(tmp_path)).describedNow == 0
    assert embedder.batches == batches

    makePicture(changed, "#00ff00", size=(80, 60))
    makePicture(tmp_path / "c.png", "#0000ff")
    outcome = runToTheEnd(qtbot, indexer, folderOf(tmp_path))
    assert (outcome.describedNow, outcome.done, outcome.total) == (2, 3, 3)


def testAStoppedRunKeepsWhatItDidAndTheNextCarriesOn(qtbot, indexer, monkeypatch,
                                                     tmp_path) -> None:
    for number in range(6):
        makePicture(tmp_path / f"{number}.png", "#808080")
    monkeypatch.setattr(appConfig, "indexSaveEveryImages", 1)
    slow = ColourEmbedder()
    original = slow.embed

    def embedSlowly(batch):
        time.sleep(0.15)  # on the job's thread, so there is time to stop it part way
        return original(batch)

    slow.embed = embedSlowly
    indexer.makeEmbedder = lambda: slow
    indexer.describe(folderOf(tmp_path))
    qtbot.waitUntil(lambda: slow.batches >= 2, timeout=10000)

    with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
        indexer.stop()

    stopped = ended.args[0]
    assert stopped.phase == IndexPhase.stopped and 2 <= stopped.describedNow < 6
    carriedOn = runToTheEnd(qtbot, indexer, folderOf(tmp_path))
    assert carriedOn.phase == IndexPhase.finished
    assert carriedOn.describedNow == 6 - stopped.describedNow


def testAFileThatIsNoPictureIsNotedAndNotTriedAgain(qtbot, indexer, tmp_path) -> None:
    makePicture(tmp_path / "good.png", "#ff0000")
    (tmp_path / "broken.jpg").write_text("not a picture")

    outcome = runToTheEnd(qtbot, indexer, folderOf(tmp_path))

    assert (outcome.describedNow, outcome.unreadable, outcome.done) == (1, 1, 2)
    assert runToTheEnd(qtbot, indexer, folderOf(tmp_path)).describedNow == 0
    assert coverageOf(qtbot, indexer, folderOf(tmp_path)) == IndexCoverage(2, 1, 1)


def testCoverageCountsTheDescribedImagesInTheFolders(qtbot, indexer, tmp_path) -> None:
    makePicture(tmp_path / "a" / "1.png", "#ff0000")
    makePicture(tmp_path / "b" / "2.png", "#ff0000")
    assert coverageOf(qtbot, indexer, folderOf(tmp_path)) == IndexCoverage(2, 0, 0)

    runToTheEnd(qtbot, indexer, folderOf(tmp_path / "a"))

    assert coverageOf(qtbot, indexer, folderOf(tmp_path)) == IndexCoverage(2, 1, 0)
    assert coverageOf(qtbot, indexer, folderOf(tmp_path / "a")) == IndexCoverage(1, 1, 0)


def testAModelThatCannotStartEndsTheRunWithAMessage(qtbot, indexer, tmp_path) -> None:
    makePicture(tmp_path / "a.png", "#ff0000")

    def broken():
        raise RuntimeError("bad file")

    indexer.makeEmbedder = broken
    with qtbot.waitSignal(indexer.failed, timeout=10000) as failed:
        with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
            indexer.describe(folderOf(tmp_path))

    title, message = failed.args
    assert title == "Could Not Index the Images" and "bad file" in message
    assert str(appConfig.modelsDir) in message  # what to delete to download it again
    assert ended.args[0].phase == IndexPhase.stopped
    assert not indexer.isBusy()


def testOneRunAtATime(qtbot, indexer, tmp_path) -> None:
    makePicture(tmp_path / "a.png", "#ff0000")
    with qtbot.waitSignal(indexer.finished, timeout=10000):
        indexer.describe(folderOf(tmp_path))
        worker = indexer.runWorker
        indexer.describe(folderOf(tmp_path))
        assert indexer.runWorker is worker


def testAMissingModelIsDownloadedThenTheImagesDescribed(qtbot, embedder, monkeypatch,
                                                        tmp_path) -> None:
    content = b"a model" * 100
    published = tmp_path / "published.onnx"
    published.write_bytes(content)
    model = dataclasses.replace(modelFiles.clipVitB32, imageFile=ModelFile(
        published.as_uri(), "vision_model.onnx", hashlib.sha256(content).hexdigest(),
        len(content)))
    makePicture(tmp_path / "pictures" / "a.png", "#ff0000")
    indexer = ImageIndexer(model, makeEmbedder=lambda: embedder)
    phases: list[IndexPhase] = []
    indexer.progressed.connect(lambda progress: phases.append(progress.phase))

    assert not indexer.isInstalled()
    with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
        indexer.describe(folderOf(tmp_path / "pictures"))

    assert indexer.isInstalled()
    assert phases[0] == IndexPhase.downloading
    assert IndexPhase.loading in phases  # then the model was started on the images
    assert ended.args[0].describedNow == 1
    indexer.shutDown(5000)


def publish(folder, name: str, content: bytes) -> ModelFile:
    source = folder / "published" / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(content)
    return ModelFile(source.as_uri(), name, hashlib.sha256(content).hexdigest(), len(content))


def modelWithText(tmp_path) -> tuple:
    """The model, published in `tmp_path` as small files: (model, its image file, text files)."""
    imageFile = publish(tmp_path, "vision_model.onnx", b"image half" * 100)
    text = TextModelFiles(publish(tmp_path, "text_model.onnx", b"text half" * 300),
                          publish(tmp_path, "vocab.json", b"{}"),
                          publish(tmp_path, "merges.txt", b"#version: 0.2\n"))
    model = dataclasses.replace(modelFiles.clipVitB32, imageFile=imageFile, text=text)
    return model, imageFile, text


def testDescribeItsTextHalfIsDownloadedWithTheModelWhenAskedFor(qtbot, embedder,
                                                                 tmp_path) -> None:
    model, imageFile, text = modelWithText(tmp_path)
    makePicture(tmp_path / "pictures" / "a.png", "#ff0000")
    indexer = ImageIndexer(model, makeEmbedder=lambda: embedder)
    downloads: list[IndexProgress] = []
    indexer.progressed.connect(
        lambda progress: progress.phase == IndexPhase.downloading and downloads.append(progress))

    assert indexer.missingFiles(withText=True) == [imageFile, *text.files()]
    with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
        indexer.describe(folderOf(tmp_path / "pictures"), withText=True)

    assert indexer.isInstalled() and indexer.isTextInstalled()
    total = sum(file.size for file in (imageFile, *text.files()))
    assert downloads[-1].done == downloads[-1].total == total  # one bar for all the files
    assert ended.args[0].describedNow == 1
    indexer.shutDown(5000)


def testOnlyTheTextHalfIsDownloadedWhenTheModelIsHere(qtbot, embedder, monkeypatch,
                                                      tmp_path) -> None:
    model, imageFile, text = modelWithText(tmp_path)
    monkeypatch.setattr(modelFiles, "isInstalled", lambda model: True)
    indexer = ImageIndexer(model, makeEmbedder=lambda: embedder)

    assert indexer.missingFiles(withText=False) == []
    assert indexer.missingFiles(withText=True) == list(text.files())
    with qtbot.waitSignal(indexer.finished, timeout=10000):
        indexer.describe(folderOf(tmp_path / "pictures"), withText=True)

    assert indexer.isTextInstalled()
    assert not modelFiles.filePath(model, imageFile).exists()
    indexer.shutDown(5000)


def testAFailedDownloadSaysWhyAndEndsTheRun(qtbot, embedder, tmp_path) -> None:
    model = dataclasses.replace(modelFiles.clipVitB32, imageFile=ModelFile(
        (tmp_path / "nowhere.onnx").as_uri(), "vision_model.onnx", "0" * 64, 10))
    indexer = ImageIndexer(model, makeEmbedder=lambda: embedder)
    with qtbot.waitSignal(indexer.failed, timeout=10000) as failed:
        with qtbot.waitSignal(indexer.finished, timeout=10000):
            indexer.describe(folderOf(tmp_path))
    assert failed.args[0] == "Could Not Download the AI Model"
    assert not indexer.isInstalled() and not indexer.isBusy()
    indexer.shutDown(5000)


def testAnIndexThatCannotBeKeptEndsTheRunWithAMessage(qtbot, indexer, monkeypatch,
                                                      tmp_path) -> None:
    makePicture(tmp_path / "a.png", "#ff0000")
    monkeypatch.setattr(indexer, "databasePath", lambda: tmp_path)  # a folder, not a file
    with qtbot.waitSignal(indexer.failed, timeout=10000) as failed:
        with qtbot.waitSignal(indexer.finished, timeout=10000) as ended:
            indexer.describe(folderOf(tmp_path))
    assert "could not be read or saved" in failed.args[1]
    assert ended.args[0].phase == IndexPhase.stopped

    with qtbot.waitSignal(indexer.coverageFailed, timeout=10000) as countFailed:
        indexer.countCoverage(folderOf(tmp_path))
    assert countFailed.args[0] == "Could Not Count the Indexed Images"
