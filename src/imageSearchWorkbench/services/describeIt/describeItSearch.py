"""The Describe It search: the images in the search folders that best show a description.

The AI model that indexes the images (services/imageIndex/) has a text half
that turns words into a vector of the same kind, pointing the way the
vectors of pictures showing them point. Each image indexed is scored by its
best part - the whole picture or one of its tiles - so a canoe filling a
corner of a lake counts as much as a close-up of one. The best matches are
listed, the best first; there is no threshold, as the scores are not on a
scale people can set: the list is as long as Maximum Results asks.

Only images already indexed are compared: the others are counted in the
outcome, for a note that Index Images indexes them. The text half not
downloaded yet, or failing to start, is a failure: the outcome says why, for
a dialog. The model reads English; descriptions in other languages match
poorly.

It runs on SearchWorker's thread and checks `shouldStop` while listing the
images, so a new search cuts it short. `onProgress` gets a line of news.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import numpy as np

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp, ImageModel
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services.duplicates.duplicateSearch import matchingStamps, noNews
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.clipTokenizer import ClipTokenizer
from imageSearchWorkbench.services.imageIndex.embeddingModel import (
    OnnxTextEmbedder,
    TextEmbedder,
)
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath
from imageSearchWorkbench.services.imageIndex.indexText import describeModelError
from imageSearchWorkbench.services.imageSearchService import notAppliedYet

logger = logging.getLogger(__name__)


def noTextModelText(model: ImageModel) -> str:
    return (f"Describe It needs the text half of the AI model, {model.name}, which is not "
            "on this computer yet.\n\nPress Index Images on the Search Parameters tab: it "
            "downloads it, and indexes the images in the search folders that are not "
            "indexed yet.")


def startTextModel(model: ImageModel) -> TextEmbedder:
    """The real text half, as downloaded: its tokenizer files and its model."""
    text = model.text
    tokenizer = ClipTokenizer.fromFiles(modelFiles.filePath(model, text.vocabulary),
                                        modelFiles.filePath(model, text.merges))
    return OnnxTextEmbedder(modelFiles.filePath(model, text.model), tokenizer,
                            appConfig.indexThreads)


def findDescribed(
    parameters: SearchParameters,
    shouldStop: Callable[[], bool] = lambda: False,
    onProgress: Callable[[str], None] = noNews,
    makeEmbedder: Callable[[], TextEmbedder] | None = None,
) -> SearchOutcome:
    """`makeEmbedder` starts the text half; the default runs the real one, if downloaded."""
    query = parameters.textSearch.query.strip()
    outcome = SearchOutcome(notApplied=notAppliedYet(parameters), query=query)
    if not query:  # Start Search asks for one first; this is only a safeguard
        outcome.failure = "Type a description to search for."
        return outcome
    # The description first: if the model is missing, that is said before a long walk.
    onProgress("Reading the description...")
    vector = queryVector(query, outcome, makeEmbedder)
    if vector is None:
        return outcome
    stamps = matchingStamps(parameters, outcome, shouldStop)
    if outcome.stopped:
        return outcome
    onProgress(f"Comparing {len(stamps):,} images with the description...")
    scores = indexedScores(stamps, vector, outcome)
    listBestMatches(outcome, stamps, scores, parameters.textSearch.maxResults)
    return outcome


def queryVector(query: str, outcome: SearchOutcome,
                makeEmbedder: Callable[[], TextEmbedder] | None) -> np.ndarray | None:
    """The description's vector, of length 1; None, with the failure said, if it cannot be had."""
    model = modelFiles.defaultImageModel
    if makeEmbedder is None:
        if not modelFiles.isTextInstalled(model):
            outcome.failure = noTextModelText(model)
            return None
        def makeEmbedder() -> TextEmbedder:
            return startTextModel(model)
    try:
        vector = np.asarray(makeEmbedder().embed(query), dtype=np.float32)
    except Exception as error:  # noqa: BLE001 - said in the dialog, with what to do
        logger.exception("The text model failed on %r", query)
        outcome.failure = describeModelError(error, model)
        return None
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


def indexedScores(stamps: list[FileStamp], vector: np.ndarray,
                  outcome: SearchOutcome) -> dict[str, float]:
    """How well each image indexed matches, by fileKey; the others are counted in `outcome`."""
    store = IndexStore(indexPath(appConfig.imageIndexDir, modelFiles.defaultImageModel.id))
    try:
        scores, outcome.unreadableImages = store.bestPartScores(stamps, vector)
    finally:
        store.close()
    outcome.compared = len(scores)
    outcome.notDescribed = len(stamps) - len(scores) - outcome.unreadableImages
    return scores


def listBestMatches(outcome: SearchOutcome, stamps: list[FileStamp], scores: dict[str, float],
                    maxResults: int) -> None:
    """Up to `maxResults` of the images scored, the best first; equal ones in folder order."""
    scored = [(scores[key], index) for index, key in
              enumerate(fileKey(stamp.path) for stamp in stamps) if key in scores]
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    for _score, index in scored[:max(1, min(maxResults, appConfig.maxListedResults))]:
        outcome.images.append(stamps[index].path)
    outcome.matchedCount = len(outcome.images)
