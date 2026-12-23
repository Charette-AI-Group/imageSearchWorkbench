"""The Like an Image search: images in the search folders that look like one picture.

Toward Nearly Identical it answers "is this picture in my folders already?":
it lists the copies of the picture chosen - resized, saved again, in another
format - or says plainly that there are none. Toward Loosely Alike it finds
pictures of the same scene too. The most alike are listed first, each with
how alike it is (duplicateGroups.alikeByHash and alikeByVector).

It compares the picture with the images the rest of the search keeps, the
same way Duplicates compares them with each other, and with the same kept
hashes or image descriptions (duplicateSearch.py). The picture itself is left
out when it is in the search folders, or every search would find it; a copy
of it elsewhere in them is listed, as that is what was asked.

By Cropped or Printed Copy, the default, it finds copies of the picture, and also
the image it was cut from (croppedCopy/originalsSearch.py), which neither of
the other two does.

By AI Image Embeddings, the picture's own vector comes from the image index
when it is described there, and is worked out with the AI model otherwise.
A picture that cannot be read, or a model not downloaded yet, is a failure:
the outcome says why, for a dialog.

It runs on SearchWorker's thread and checks `shouldStop` while reading, so a
new search cuts it short. `onProgress` gets a line of news now and then.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path

import numpy as np

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp, ImageModel
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchParameters, SimilarityMethod
from imageSearchWorkbench.services.croppedCopy import originalsSearch
from imageSearchWorkbench.services.duplicates.duplicateGroups import alikeByHash, alikeByVector
from imageSearchWorkbench.services.duplicates.duplicateSearch import (
    describedVectors,
    hashesOf,
    matchingStamps,
    noNews,
    readableHashes,
)
from imageSearchWorkbench.services.duplicates.perceptualHash import hashImage, readSmall
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.embeddingModel import (
    ImageEmbedder,
    OnnxImageEmbedder,
)
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey
from imageSearchWorkbench.services.imageIndex.imagePixels import (
    UnreadablePicture,
    modelInput,
    readPicture,
)
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath
from imageSearchWorkbench.services.imageIndex.indexText import describeModelError
from imageSearchWorkbench.services.imageIndex.tiles import wholePicture
from imageSearchWorkbench.services.imageSearchService import notAppliedYet

logger = logging.getLogger(__name__)

Scored = tuple[list[FileStamp], np.ndarray]  # the images compared, and how alike each is


def unreadableText(picture: Path) -> str:
    return (f"{picture.name} could not be read as a picture, so there is nothing to "
            f"compare the images in the search folders with:\n\n{picture}\n\n"
            "Choose another picture, such as a JPEG or PNG file.")


def noModelText(model: ImageModel) -> str:
    return (f"Comparing by AI Image Embeddings needs the AI model, {model.name}, which is "
            "not on this computer yet.\n\nPress Index Images on the Search Parameters "
            "tab: it downloads the model and indexes the images in the search folders. "
            "Or choose another Method under More Options, which needs no model.")


def findLikeImage(
    parameters: SearchParameters,
    shouldStop: Callable[[], bool] = lambda: False,
    onProgress: Callable[[str], None] = noNews,
    makeEmbedder: Callable[[], ImageEmbedder] | None = None,
) -> SearchOutcome:
    """`makeEmbedder` starts the AI model, when it is needed; the default runs the real one."""
    similarity = parameters.similarity
    outcome = SearchOutcome(notApplied=notAppliedYet(parameters),
                            reference=similarity.referenceImage, method=similarity.likeMethod,
                            thresholdPercent=similarity.thresholdPercent)
    picture = similarity.referenceImage
    if picture is None:  # Start Search asks for one first; this is only a safeguard
        outcome.failure = "Choose the picture to look for."
        return outcome
    stamps = matchingStamps(parameters, outcome, shouldStop)
    if outcome.stopped:
        return outcome
    stamps = leaveOutPicture(stamps, picture, outcome)
    match similarity.likeMethod:
        case SimilarityMethod.aiEmbedding:
            scored = scoreByVector(picture, stamps, outcome, makeEmbedder)
        case SimilarityMethod.croppedCopy:
            scored = scoreByCrop(picture, stamps, outcome, shouldStop, onProgress)
        case _:
            scored = scoreByHash(picture, stamps, outcome, shouldStop, onProgress)
    if scored is not None:
        listMostAlike(outcome, *scored, similarity.maxResults)
    return outcome


def sameFile(first: Path, second: Path) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


def leaveOutPicture(stamps: list[FileStamp], picture: Path,
                    outcome: SearchOutcome) -> list[FileStamp]:
    """`stamps` without the picture's own file, noted in `outcome` if it was there."""
    name = picture.name.casefold()
    # Only files of its name can be it, so only those are asked about.
    kept = [stamp for stamp in stamps
            if stamp.path.name.casefold() != name or not sameFile(stamp.path, picture)]
    outcome.referenceInFolders = len(kept) < len(stamps)
    return kept


def listMostAlike(outcome: SearchOutcome, compared: list[FileStamp], percents: np.ndarray,
                  maxResults: int) -> None:
    """Up to `maxResults` of those at least as alike as asked for, the most alike first.

    Equally alike ones keep their folder order. matchedCount counts them all,
    so the outcome can say how many more there were.
    """
    outcome.compared = len(compared)
    order = np.argsort(-percents, kind="stable").tolist()
    kept = [index for index in order if percents[index] >= outcome.thresholdPercent]
    outcome.matchedCount = len(kept)
    for index in kept[:max(1, min(maxResults, appConfig.maxListedResults))]:
        outcome.images.append(compared[index].path)
        outcome.alike.append(int(percents[index]))


# ------------------------------------------------------------- by hash --

def scoreByHash(picture: Path, stamps: list[FileStamp], outcome: SearchOutcome,
                shouldStop: Callable[[], bool],
                onProgress: Callable[[str], None]) -> Scored | None:
    """How alike each image's hash is to the picture's; None if stopped or it cannot be read."""
    target = hashImage(picture)
    if target is None:
        outcome.failure = unreadableText(picture)
        return None
    hashes = hashesOf(stamps, shouldStop, onProgress)
    if hashes is None:
        outcome.stopped = True
        return None
    compared, (shapes, colours) = readableHashes(stamps, hashes, outcome)
    onProgress(f"Comparing {len(compared):,} images...")
    return compared, alikeByHash(target.shape, target.colour, shapes, colours)


# ------------------------------------------------------------- by crop --

def scoreByCrop(picture: Path, stamps: list[FileStamp], outcome: SearchOutcome,
                shouldStop: Callable[[], bool],
                onProgress: Callable[[str], None]) -> Scored | None:
    """How well the picture fits inside each image; None if stopped or it cannot be read."""
    image = readSmall(picture)
    if image.isNull():
        outcome.failure = unreadableText(picture)
        return None
    thumbnails = originalsSearch.thumbnailsOf(stamps, shouldStop, onProgress)
    percents = None
    if thumbnails is not None:
        read = [(stamp, thumbnail) for stamp in stamps
                if (thumbnail := thumbnails.get(fileKey(stamp.path))) is not None]
        outcome.unreadableImages = len(stamps) - len(read)
        onProgress(f"Comparing {len(read):,} images...")
        percents = originalsSearch.alikeByCrop(
            image, [stamp.path for stamp, _ in read], [levels for _, levels in read], shouldStop)
    if percents is None:
        outcome.stopped = True
        return None
    return [stamp for stamp, _ in read], percents


# --------------------------------------------------------------- by AI --

def scoreByVector(picture: Path, stamps: list[FileStamp], outcome: SearchOutcome,
                  makeEmbedder: Callable[[], ImageEmbedder] | None) -> Scored | None:
    """How alike each described image is to the picture; None if its vector cannot be had."""
    vector = pictureVector(picture, outcome, makeEmbedder)
    if vector is None:
        return None
    compared, vectors = describedVectors(stamps, outcome)
    if not compared:
        return compared, np.zeros(0, dtype=np.int64)
    return compared, alikeByVector(vector, vectors)


def pictureVector(picture: Path, outcome: SearchOutcome,
                  makeEmbedder: Callable[[], ImageEmbedder] | None) -> np.ndarray | None:
    """The picture's whole-picture vector, of length 1: from the index, or worked out now."""
    try:
        status = picture.stat()
    except OSError:
        outcome.failure = unreadableText(picture)
        return None
    model = modelFiles.defaultImageModel
    store = IndexStore(indexPath(appConfig.imageIndexDir, model.id))
    try:
        known, _ = store.wholePictureVectors(
            [FileStamp(picture, status.st_mtime, status.st_size)])
    finally:
        store.close()
    vector = known.get(fileKey(picture))
    if vector is None:
        vector = embedPicture(picture, outcome, makeEmbedder)
        if vector is None:
            return None
    vector = np.asarray(vector, dtype=np.float32)
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


def embedPicture(picture: Path, outcome: SearchOutcome,
                 makeEmbedder: Callable[[], ImageEmbedder] | None) -> np.ndarray | None:
    """Describe the whole picture with the AI model, as Index Images would."""
    model = modelFiles.defaultImageModel
    if makeEmbedder is None:
        if not modelFiles.isInstalled(model):
            outcome.failure = noModelText(model)
            return None
        def makeEmbedder() -> ImageEmbedder:
            return OnnxImageEmbedder(modelFiles.modelFilePath(model), appConfig.indexThreads)
    try:
        image = readPicture(str(picture), appConfig.indexReadEdge)
    except UnreadablePicture:
        outcome.failure = unreadableText(picture)
        return None
    try:
        return makeEmbedder().embed(modelInput(image, [wholePicture], model))[0]
    except Exception as error:  # noqa: BLE001 - said in the dialog, with what to do
        logger.exception("The model failed on %s", picture)
        outcome.failure = describeModelError(error, model)
        return None
