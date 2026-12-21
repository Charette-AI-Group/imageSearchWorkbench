"""Tests for the Describe It search, with a stand-in for the AI model's text half."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from searchFixtures import makeImages, stampOf, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import SearchKind, SearchParameters
from imageSearchWorkbench.services.describeIt import describeItSearch
from imageSearchWorkbench.services.describeIt.describeItSearch import findDescribed
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath

directions = {"red": 0, "green": 1, "blue": 2}  # each colour word points its own way


class WordEmbedder:
    """Stands in for the text half: a description points the way of its colour words."""

    def __init__(self) -> None:
        self.read: list[str] = []

    def embed(self, text: str) -> np.ndarray:
        self.read.append(text)
        vector = np.full(4, 0.01, dtype=np.float32)
        for word in text.lower().split():
            if word in directions:
                vector[directions[word]] += 1
        return vector  # the search makes it of length 1


def unit(*values: float) -> np.ndarray:
    vector = np.array(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def index(path: Path, *parts: np.ndarray) -> None:
    """Put `path` in the image index, its whole picture first, then its tiles."""
    store = IndexStore(indexPath(appConfig.imageIndexDir, modelFiles.defaultImageModel.id))
    store.put(stampOf(path), np.zeros((len(parts), 4), np.float32), np.stack(parts))
    store.close()


def describeSearch(folder: Path, query: str, maxResults: int = 50) -> SearchParameters:
    parameters = withFolder(folder)
    parameters.kind = SearchKind.description
    parameters.textSearch.query = query
    parameters.textSearch.maxResults = maxResults
    return parameters


def search(parameters: SearchParameters, embedder: WordEmbedder | None = None, **options):
    made = embedder or WordEmbedder()
    return findDescribed(parameters, makeEmbedder=lambda: made, **options)


def testTheBestMatchesAreListedTheBestFirst(tmp_path) -> None:
    reddish, redTile, blue = makeImages(tmp_path, "reddish.png", "redTile.png", "blue.png")
    index(reddish, unit(1, 1, 0, 0))
    index(redTile, unit(0, 0, 1, 0), unit(1, 0, 0, 0))  # red fills one tile: it counts
    index(blue, unit(0, 0, 1, 0))
    embedder = WordEmbedder()

    outcome = search(describeSearch(tmp_path, "  A red canoe ", maxResults=2), embedder)

    assert embedder.read == ["A red canoe"]
    assert outcome.images == [redTile, reddish]
    assert outcome.query == "A red canoe" and outcome.failure == ""
    assert outcome.compared == 3 and outcome.matchedCount == 2 and not outcome.truncated


def testEquallyGoodMatchesKeepTheirFolderOrder(tmp_path) -> None:
    images = makeImages(tmp_path, "a.png", "b.png", "c.png")
    for image in images:
        index(image, unit(1, 0, 0, 0))

    assert search(describeSearch(tmp_path, "red")).images == images


def testImagesNotIndexedAreCountedButNotCompared(tmp_path) -> None:
    indexed, _new, broken = makeImages(tmp_path, "indexed.png", "new.png", "broken.png")
    index(indexed, unit(1, 0, 0, 0))
    store = IndexStore(indexPath(appConfig.imageIndexDir, modelFiles.defaultImageModel.id))
    store.putUnreadable(stampOf(broken), "not a picture")
    store.close()

    outcome = search(describeSearch(tmp_path, "red"))

    assert outcome.images == [indexed] and outcome.compared == 1
    assert outcome.notDescribed == 1 and outcome.unreadableImages == 1


def testTheRestOfTheSearchNarrowsWhatIsCompared(tmp_path) -> None:
    beach, garden = makeImages(tmp_path, "beach.png", "garden.png")
    index(beach, unit(0, 1, 0, 0))
    index(garden, unit(1, 0, 0, 0))
    parameters = describeSearch(tmp_path, "red")
    parameters.fileNameText = "beach"

    outcome = search(parameters)

    assert outcome.images == [beach] and outcome.compared == 1


def testWithoutTheTextHalfTheSearchSaysHowToGetIt(tmp_path) -> None:
    makeImages(tmp_path, "a.png")

    outcome = findDescribed(describeSearch(tmp_path, "red"))  # the real model: not here

    assert outcome.failure == describeItSearch.noTextModelText(modelFiles.defaultImageModel)
    assert "Press Index Images" in outcome.failure and outcome.images == []


def testATextModelThatCannotStartSaysWhatToDo(tmp_path) -> None:
    makeImages(tmp_path, "a.png")

    def broken() -> WordEmbedder:
        raise RuntimeError("bad file")

    outcome = findDescribed(describeSearch(tmp_path, "red"), makeEmbedder=broken)

    assert "could not be started: bad file" in outcome.failure and outcome.images == []


def testAStoppedSearchListsNothing(tmp_path) -> None:
    image, = makeImages(tmp_path, "a.png")
    index(image, unit(1, 0, 0, 0))

    outcome = search(describeSearch(tmp_path, "red"), shouldStop=lambda: True)

    assert outcome.stopped and outcome.images == []


def testNothingToSearchForIsAFailure(tmp_path) -> None:
    outcome = search(describeSearch(tmp_path, "   "))
    assert outcome.failure == "Type a description to search for."
