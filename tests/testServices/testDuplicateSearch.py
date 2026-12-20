"""Tests for the Duplicates search, on real picture files."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from searchFixtures import makePicture, saveCopy, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.models.searchParameters import SearchKind, SimilarityMethod
from imageSearchWorkbench.services.duplicates import duplicateSearch
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath


def picturesWithCopies(folder: Path) -> dict[str, Path]:
    """Three pictures; the first with two copies (one in a subfolder), the third with one."""
    a = makePicture(folder / "a.jpg", seed=1)
    pictures = {
        "a": a,
        "a copy": saveCopy(a, folder / "a copy.png"),
        "a small": saveCopy(a, folder / "sub" / "a small.jpg", scale=0.5, quality=60),
        "b": makePicture(folder / "b.jpg", seed=2),
        "c": makePicture(folder / "c.jpg", seed=3),
    }
    pictures["c copy"] = saveCopy(pictures["c"], folder / "zz c copy.jpg", scale=0.8)
    return pictures


def duplicatesIn(folder: Path):
    parameters = withFolder(folder)
    parameters.kind = SearchKind.duplicates
    return parameters


def testCopiesAreListedGroupByGroupInFolderOrder(qapp, tmp_path) -> None:
    pictures = picturesWithCopies(tmp_path)

    outcome = duplicateSearch.findDuplicates(duplicatesIn(tmp_path))

    assert outcome.duplicates and outcome.compared == 6
    # By name within a folder, a subfolder's after its folder's files; groups by first image.
    assert outcome.images == [pictures["a copy"], pictures["a"], pictures["a small"],
                              pictures["c"], pictures["c copy"]]
    assert outcome.groupOf == [1, 1, 1, 2, 2]
    assert outcome.matchedCount == 5 and outcome.groupCount == 2
    assert outcome.notApplied == []


def testTheRestOfTheSearchStillApplies(qapp, tmp_path) -> None:
    pictures = picturesWithCopies(tmp_path)
    parameters = duplicatesIn(tmp_path)
    parameters.folder.extensions = ("jpg",)  # the PNG copy is not looked at

    outcome = duplicateSearch.findDuplicates(parameters)

    assert outcome.images == [pictures["a"], pictures["a small"],
                              pictures["c"], pictures["c copy"]]


def testHashesAreKeptSoTheNextSearchReadsOnlyWhatChanged(qapp, tmp_path, monkeypatch) -> None:
    pictures = picturesWithCopies(tmp_path / "photos")
    read: list[Path] = []
    original = duplicateSearch.hashImage

    def counting(path: Path):
        read.append(path)
        return original(path)

    monkeypatch.setattr(duplicateSearch, "hashImage", counting)
    parameters = duplicatesIn(tmp_path / "photos")
    first = duplicateSearch.findDuplicates(parameters)
    assert len(read) == 6

    read.clear()
    assert duplicateSearch.findDuplicates(parameters).images == first.images
    assert read == []

    later = os.stat(pictures["b"]).st_mtime + 10
    os.utime(pictures["b"], (later, later))
    duplicateSearch.findDuplicates(parameters)
    assert read == [pictures["b"]]
    assert (appConfig.imageIndexDir / "perceptualHashes.sqlite").exists()


def testAFileThatIsNotAPictureIsCountedApart(qapp, tmp_path) -> None:
    picturesWithCopies(tmp_path)
    (tmp_path / "broken.jpg").write_text("not a picture", encoding="utf-8")

    outcome = duplicateSearch.findDuplicates(duplicatesIn(tmp_path))

    assert outcome.unreadableImages == 1 and outcome.compared == 6
    assert outcome.groupCount == 2


def testProgressIsReportedAndStoppingEndsTheSearch(qapp, tmp_path) -> None:
    picturesWithCopies(tmp_path)
    news: list[str] = []

    duplicateSearch.findDuplicates(duplicatesIn(tmp_path), onProgress=news.append)

    assert "Reading images: 6 of 6" in news
    assert news[-1] == "Comparing 6 images..."
    assert duplicateSearch.findDuplicates(duplicatesIn(tmp_path), lambda: True).stopped


def describe(stamps: list[FileStamp], vectors: list[np.ndarray]) -> None:
    """Put whole-picture vectors (and one tile each) in the image index, as if described."""
    store = IndexStore(indexPath(appConfig.imageIndexDir, modelFiles.defaultImageModel.id))
    for stamp, vector in zip(stamps, vectors):
        vector = vector / np.linalg.norm(vector)
        tiles = np.stack([vector, np.roll(vector, 1)])
        store.put(stamp, np.zeros((2, 4), np.float32), tiles)
    store.close()


def stampOf(path: Path) -> FileStamp:
    status = path.stat()
    return FileStamp(path, status.st_mtime, status.st_size)


def testByAiTheImageIndexIsComparedAndTheUndescribedAreCounted(qapp, tmp_path) -> None:
    pictures = [makePicture(tmp_path / f"{name}.jpg", seed)
                for seed, name in enumerate(["a", "a edited", "b", "new"])]
    first = np.array([1.0, 0.0, 0.0, 0.0])
    edited = np.array([0.99, np.sqrt(1 - 0.99**2), 0.0, 0.0])  # cosine 0.99: 95 % alike
    other = np.array([0.0, 0.0, 1.0, 0.0])
    describe([stampOf(path) for path in pictures[:3]], [first, edited, other])
    parameters = duplicatesIn(tmp_path)
    parameters.similarity.method = SimilarityMethod.aiEmbedding

    outcome = duplicateSearch.findDuplicates(parameters)

    a, aEdited = pictures[:2]
    assert outcome.images == [aEdited, a]  # "a edited" sorts first: a space before a dot
    assert outcome.groupOf == [1, 1]
    assert outcome.compared == 3 and outcome.notDescribed == 1
    parameters.similarity.thresholdPercent = 96
    assert duplicateSearch.findDuplicates(parameters).images == []
