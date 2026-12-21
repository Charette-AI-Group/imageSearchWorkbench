"""Tests for the Like an Image search, on real picture files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from searchFixtures import describe, likeSearch, makePicture, saveCopy, stampOf

from imageSearchWorkbench.models.searchParameters import SimilarityMethod
from imageSearchWorkbench.services.duplicates.likeImageSearch import findLikeImage

byAi = SimilarityMethod.aiEmbedding


def folderWithCopiesOf(picture: Path, folder: Path) -> dict[str, Path]:
    """Two copies of `picture` in `folder`, one in a subfolder, and two other pictures."""
    return {
        "copy": saveCopy(picture, folder / "copy.png"),
        "small": saveCopy(picture, folder / "sub" / "small.jpg", scale=0.5, quality=60),
        "b": makePicture(folder / "b.jpg", seed=2),
        "c": makePicture(folder / "c.jpg", seed=3),
    }


def testCopiesOfAPictureAreListedTheMostAlikeFirst(qapp, tmp_path) -> None:
    picture = makePicture(tmp_path / "new" / "Beach.jpg", seed=1)
    found = folderWithCopiesOf(picture, tmp_path / "folder")

    outcome = findLikeImage(likeSearch(tmp_path / "folder", picture))

    assert set(outcome.images) == {found["copy"], found["small"]}
    assert outcome.alike == sorted(outcome.alike, reverse=True)
    assert outcome.alike[outcome.images.index(found["copy"])] == 100  # the PNG: the same
    assert all(percent >= 90 for percent in outcome.alike)
    assert outcome.compared == 4 and outcome.matchedCount == 2
    assert not outcome.referenceInFolders and outcome.failure == ""
    assert outcome.reference == picture and outcome.thresholdPercent == 90


def testOnlyTheMostAlikeAreListedUpToMaximumResults(qapp, tmp_path) -> None:
    picture = makePicture(tmp_path / "new" / "Beach.jpg", seed=1)
    found = folderWithCopiesOf(picture, tmp_path / "folder")
    parameters = likeSearch(tmp_path / "folder", picture)
    parameters.similarity.maxResults = 1

    outcome = findLikeImage(parameters)

    assert outcome.images == [found["copy"]] and outcome.alike == [100]  # the most alike
    assert outcome.matchedCount == 2 and outcome.truncated  # the other is still counted


def testThePictureItselfIsLeftOutWhenItIsInTheFolders(qapp, tmp_path) -> None:
    picture = makePicture(tmp_path / "Beach.jpg", seed=1)
    found = folderWithCopiesOf(picture, tmp_path)

    outcome = findLikeImage(likeSearch(tmp_path, picture))

    assert set(outcome.images) == {found["copy"], found["small"]}
    assert outcome.referenceInFolders and outcome.compared == 4


def testAPictureWithNoCopyFindsNoneAndSaysHowManyWereCompared(qapp, tmp_path) -> None:
    folderWithCopiesOf(makePicture(tmp_path / "Beach.jpg", seed=1), tmp_path / "folder")
    stranger = makePicture(tmp_path / "Stranger.jpg", seed=9)

    outcome = findLikeImage(likeSearch(tmp_path / "folder", stranger))

    assert outcome.images == [] and outcome.matchedCount == 0 and outcome.compared == 4


def testAPictureThatCannotBeReadIsAFailure(qapp, tmp_path) -> None:
    makePicture(tmp_path / "folder" / "a.jpg", seed=1)
    notes = tmp_path / "notes.jpg"
    notes.write_text("not a picture")

    outcome = findLikeImage(likeSearch(tmp_path / "folder", notes))

    assert "notes.jpg could not be read as a picture" in outcome.failure
    assert outcome.images == []


def testStoppingEndsTheSearch(qapp, tmp_path) -> None:
    picture = makePicture(tmp_path / "Beach.jpg", seed=1)
    folderWithCopiesOf(picture, tmp_path / "folder")
    assert findLikeImage(likeSearch(tmp_path / "folder", picture), lambda: True).stopped


def unit(*values: float) -> np.ndarray:
    return np.array(values) / np.linalg.norm(values)


edited = unit(0.99, np.sqrt(1 - 0.99**2), 0.0, 0.0)  # cosine 0.99 with (1, 0, 0, 0): 95 %


def testByAiThePicturesOwnDescriptionIsUsed(qapp, tmp_path) -> None:
    pictures = [makePicture(tmp_path / f"{name}.jpg", seed)
                for seed, name in enumerate(["Beach", "Beach edited", "other", "new"])]
    describe([stampOf(path) for path in pictures[:3]],
             [unit(1, 0, 0, 0), edited, unit(0, 0, 1, 0)])

    outcome = findLikeImage(likeSearch(tmp_path, pictures[0], method=byAi))

    assert outcome.images == [pictures[1]] and outcome.alike == [95]
    assert outcome.referenceInFolders
    assert outcome.compared == 2 and outcome.notDescribed == 1  # "new" is not described


class FixedEmbedder:
    """Stands in for the AI model: one vector for whatever it is shown."""

    def __init__(self) -> None:
        self.shown: list[tuple[int, ...]] = []

    def embed(self, batch: np.ndarray) -> np.ndarray:
        self.shown.append(batch.shape)
        return np.array([edited], dtype=np.float32)


def testByAiAPictureNotDescribedIsDescribedByTheModel(qapp, tmp_path) -> None:
    folder = [makePicture(tmp_path / "folder" / f"{name}.jpg", seed)
              for seed, name in enumerate(["Beach", "other"])]
    describe([stampOf(path) for path in folder], [unit(1, 0, 0, 0), unit(0, 0, 1, 0)])
    embedder = FixedEmbedder()

    outcome = findLikeImage(
        likeSearch(tmp_path / "folder", makePicture(tmp_path / "new.jpg", 7), method=byAi),
        makeEmbedder=lambda: embedder)

    assert outcome.images == [folder[0]] and outcome.alike == [95]
    assert embedder.shown == [(1, 3, 224, 224)]  # the whole picture, once


def testByAiWithoutTheModelIsAFailureSayingWhatToDo(qapp, tmp_path) -> None:
    makePicture(tmp_path / "folder" / "a.jpg", seed=1)
    picture = makePicture(tmp_path / "new.jpg", seed=2)

    outcome = findLikeImage(likeSearch(tmp_path / "folder", picture, method=byAi))

    assert "needs the AI model" in outcome.failure and "Describe Images" in outcome.failure
