"""Tests for keeping image descriptions on disk."""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

from imageSearchWorkbench.models.imageIndex import FileStamp, IndexCoverage
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore


def stamp(name: str, modified: float = 100.0, size: int = 10) -> FileStamp:
    return FileStamp(Path("D:/Pictures") / name, modified, size)


def store(tmp_path) -> IndexStore:
    return IndexStore(tmp_path / "index.sqlite")


def vectors(count: int) -> np.ndarray:
    return np.full((count, 4), 0.5, dtype=np.float32)


def testADescriptionComesBackAsKept(tmp_path) -> None:
    index = store(tmp_path)
    boxes = np.array([[0, 0, 1, 1], [0, 0, 0.5, 0.5]], dtype=np.float32)
    index.put(stamp("a.jpg"), boxes, vectors(2))
    index.save()

    described = index.description(Path("d:/pictures/A.JPG"))  # case and separators ignored
    assert np.array_equal(described.boxes, boxes)
    assert described.vectors.dtype == np.float16 and described.vectors.shape == (2, 4)
    assert index.description(Path("D:/Pictures/b.jpg")) is None


def testOnlyImagesNotDescribedAreLeftToDo(tmp_path) -> None:
    index = store(tmp_path)
    index.put(stamp("a.jpg"), vectors(1), vectors(1))
    index.putUnreadable(stamp("broken.jpg"), "not a picture")

    toDo, described, unreadable = index.sortOut(
        [stamp("a.jpg"), stamp("broken.jpg"), stamp("new.jpg")])

    assert [item.path.name for item in toDo] == ["new.jpg"]
    assert (described, unreadable) == (1, 1)


def testAChangedFileIsDescribedAgain(tmp_path) -> None:
    index = store(tmp_path)
    index.put(stamp("a.jpg"), vectors(1), vectors(1))
    index.putUnreadable(stamp("broken.jpg"), "not a picture")

    toDo, described, unreadable = index.sortOut(
        [stamp("a.jpg", modified=200.0), stamp("broken.jpg", size=99)])

    assert len(toDo) == 2 and (described, unreadable) == (0, 0)


def testAFileReadAtLastIsNoLongerUnreadable(tmp_path) -> None:
    index = store(tmp_path)
    index.putUnreadable(stamp("a.jpg"), "not a picture")
    index.put(stamp("a.jpg"), vectors(1), vectors(1))
    assert index.coverage([stamp("a.jpg")]) == IndexCoverage(1, 1, 0)


def testDescriptionsSurviveReopening(tmp_path) -> None:
    first = store(tmp_path)
    first.put(stamp("a.jpg"), vectors(1), vectors(1))
    first.close()
    assert store(tmp_path).coverage([stamp("a.jpg"), stamp("b.jpg")]) == IndexCoverage(2, 1, 0)


def testStoresOpenedAtOnceOnANewFileAllOpen(tmp_path) -> None:
    """Counting and describing open the index together; one must not find it locked."""
    path = tmp_path / "new.sqlite"
    ready = threading.Barrier(8)
    errors: list[Exception] = []

    def openStore() -> None:
        ready.wait()
        try:
            IndexStore(path).close()
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=openStore) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []


def unit(*values: float) -> np.ndarray:
    vector = np.array(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def testEachImageIsScoredByItsBestPart(tmp_path) -> None:
    index = store(tmp_path)
    # a: the whole picture leans the way asked; b: only one tile, but squarely.
    index.put(stamp("a.jpg"), vectors(2), np.stack([unit(1, 1, 0, 0), unit(0, 0, 1, 0)]))
    index.put(stamp("b.jpg"), vectors(3),
              np.stack([unit(0, 0, 0, 1), unit(0, 1, 0, 0), unit(1, 0, 0, 0)]))
    index.save()

    scores, unreadable = index.bestPartScores([stamp("a.jpg"), stamp("b.jpg")],
                                              unit(1, 0, 0, 0))

    assert unreadable == 0
    assert np.isclose(scores["d:\\pictures\\a.jpg"], np.sqrt(0.5), atol=1e-3)
    assert np.isclose(scores["d:\\pictures\\b.jpg"], 1.0, atol=1e-3)


def testOnlyTheVeryFilesIndexedAreScored(tmp_path) -> None:
    index = store(tmp_path)
    index.put(stamp("a.jpg"), vectors(1), vectors(1))
    index.put(stamp("changed.jpg", modified=1.0), vectors(1), vectors(1))
    index.put(stamp("elsewhere.jpg"), vectors(1), vectors(1))
    index.putUnreadable(stamp("broken.jpg"), "not a picture")
    index.save()

    scores, unreadable = index.bestPartScores(
        [stamp("a.jpg"), stamp("changed.jpg"), stamp("broken.jpg"), stamp("new.jpg")],
        unit(1, 1, 1, 1))

    assert list(scores) == ["d:\\pictures\\a.jpg"] and unreadable == 1
