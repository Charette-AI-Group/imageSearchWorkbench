"""The Duplicates search: images in the search folders that are copies of each other.

It looks at the images the rest of the search keeps - the folders, the file
types, File Name Contains, the modified dates - and lists those with at least
one copy among them, group by group (duplicateGroups.py).

By Perceptual Hash, each image is read once to work out its hash, on several
threads; the hashes are kept (hashStore.py), so the next search reads only
new or changed images. By AI Image Embeddings it uses the image index's
vector for each whole picture, so it reads no pictures at all; images not
described yet are left out, and the outcome says how many.

It runs on SearchWorker's thread and checks `shouldStop` throughout, so a new
search cuts it short. `onProgress` gets a line of news now and then.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SearchParameters, SimilarityMethod
from imageSearchWorkbench.services.duplicates import duplicateGroups
from imageSearchWorkbench.services.duplicates.hashStore import HashStore, storeFileName
from imageSearchWorkbench.services.duplicates.perceptualHash import PictureHash, hashImage
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.imageFiles import fileKey
from imageSearchWorkbench.services.imageIndex.indexStore import IndexStore, indexPath
from imageSearchWorkbench.services.imageSearchService import matchingEntries, notAppliedYet

logger = logging.getLogger(__name__)

progressSeconds = 0.25  # how often onProgress hears how the reading goes
saveEvery = 200  # hashes kept between saves: a stopped search loses no more


def noNews(_line: str) -> None:
    pass


def findDuplicates(
    parameters: SearchParameters,
    shouldStop: Callable[[], bool] = lambda: False,
    onProgress: Callable[[str], None] = noNews,
) -> SearchOutcome:
    outcome = SearchOutcome(notApplied=notAppliedYet(parameters), duplicates=True)
    stamps = matchingStamps(parameters, outcome, shouldStop)
    if outcome.stopped:
        return outcome
    if parameters.similarity.method == SimilarityMethod.aiEmbedding:
        compared, values = describedVectors(stamps, outcome)
    else:
        read = hashesOf(stamps, shouldStop, onProgress)
        if read is None:
            outcome.stopped = True
            return outcome
        compared, values = readableHashes(stamps, read, outcome)
    outcome.compared = len(compared)
    onProgress(f"Comparing {len(compared):,} images...")
    groups = groupsAmong(compared, values, parameters, shouldStop)
    if groups is None:
        outcome.stopped = True
        return outcome
    listGroups(outcome, [[compared[item] for item in group] for group in groups])
    return outcome


def matchingStamps(parameters: SearchParameters, outcome: SearchOutcome,
                   shouldStop: Callable[[], bool]) -> list[FileStamp]:
    """Every image the rest of the search keeps, with what says whether it changed."""
    stamps: list[FileStamp] = []
    for entry in matchingEntries(parameters, outcome, shouldStop):
        try:
            status = entry.stat()
        except OSError:
            continue
        stamps.append(FileStamp(Path(entry.path), status.st_mtime, status.st_size))
    return stamps


def groupsAmong(compared: list[FileStamp], values: np.ndarray | tuple[np.ndarray, np.ndarray],
                parameters: SearchParameters,
                shouldStop: Callable[[], bool]) -> list[list[int]] | None:
    """Groups of indexes into `compared`; `values` are vectors, or hashes' shapes and colours."""
    threshold = parameters.similarity.thresholdPercent
    if isinstance(values, tuple):
        pairs = duplicateGroups.hashPairs(*values, threshold, shouldStop)
    else:
        pairs = duplicateGroups.vectorPairs(values, threshold, shouldStop)
    return None if pairs is None else duplicateGroups.groupsOf(len(compared), pairs)


def listGroups(outcome: SearchOutcome, groups: list[list[FileStamp]]) -> None:
    """Put `groups` in `outcome`, group by group, as many images as may be listed."""
    limit = appConfig.maxListedResults
    for number, group in enumerate(groups, start=1):
        outcome.matchedCount += len(group)
        for stamp in group[:max(0, limit - len(outcome.images))]:
            outcome.images.append(stamp.path)
            outcome.groupOf.append(number)


# ------------------------------------------------------------- by hash --

def hashesOf(stamps: list[FileStamp], shouldStop: Callable[[], bool],
             onProgress: Callable[[str], None]) -> dict[str, PictureHash | None] | None:
    """Each image's hash by fileKey (None: not a picture), read where not kept; None if stopped."""
    store = HashStore(appConfig.imageIndexDir / storeFileName)
    try:
        hashes = store.known(stamps)
        toRead = [stamp for stamp in stamps if fileKey(stamp.path) not in hashes]
        if toRead and readHashes(toRead, hashes, store, shouldStop, onProgress) is None:
            return None
        return hashes
    finally:
        store.close()


def readHashes(toRead: list[FileStamp], hashes: dict[str, PictureHash | None],
               store: HashStore,
               shouldStop: Callable[[], bool], onProgress: Callable[[str], None]) -> bool | None:
    """Read and keep the hashes of `toRead`, several at once; None if stopped."""
    lastNews = 0.0
    with ThreadPoolExecutor(max_workers=appConfig.indexThreads) as pool:
        futures: dict[Future[PictureHash | None], FileStamp] = {
            pool.submit(hashImage, stamp.path): stamp for stamp in toRead}
        for done, future in enumerate(as_completed(futures), start=1):
            if shouldStop():
                pool.shutdown(cancel_futures=True)
                store.save()
                return None
            stamp = futures[future]
            try:
                value = future.result()
            except Exception:  # noqa: BLE001 - one bad file must not end the search
                logger.exception("Could not hash %s", stamp.path)
                continue  # not kept, so it is tried again next time
            hashes[fileKey(stamp.path)] = value
            store.put(stamp, value)
            if done % saveEvery == 0:
                store.save()
            if time.monotonic() - lastNews >= progressSeconds or done == len(toRead):
                lastNews = time.monotonic()
                onProgress(f"Reading images: {done:,} of {len(toRead):,}")
    return True


def readableHashes(
    stamps: list[FileStamp], hashes: dict[str, PictureHash | None], outcome: SearchOutcome,
) -> tuple[list[FileStamp], tuple[np.ndarray, np.ndarray]]:
    """The images that are pictures, and their hashes' shapes and colours."""
    compared: list[FileStamp] = []
    read: list[PictureHash] = []
    for stamp in stamps:
        value = hashes.get(fileKey(stamp.path))
        if value is None:
            outcome.unreadableImages += 1
            continue
        compared.append(stamp)
        read.append(value)
    shapes = np.array([value.shape for value in read], dtype=np.uint64)
    colours = np.array([value.colour for value in read], dtype=np.int64)
    return compared, (shapes, colours)


# --------------------------------------------------------------- by AI --

def describedVectors(stamps: list[FileStamp],
                     outcome: SearchOutcome) -> tuple[list[FileStamp], np.ndarray]:
    """The images the index describes, and their whole-picture vectors, of length 1."""
    model = modelFiles.defaultImageModel
    store = IndexStore(indexPath(appConfig.imageIndexDir, model.id))
    try:
        vectors, outcome.unreadableImages = store.wholePictureVectors(stamps)
    finally:
        store.close()
    compared = [stamp for stamp in stamps if fileKey(stamp.path) in vectors]
    outcome.notDescribed = len(stamps) - len(compared) - outcome.unreadableImages
    if not compared:
        return compared, np.zeros((0, 1), dtype=np.float32)
    matrix = np.stack([vectors[fileKey(stamp.path)] for stamp in compared])
    # Kept as float16, they are a hair off length 1.
    matrix /= np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-12)
    return compared, matrix
