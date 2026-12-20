"""Finding the image files that match a search.

What it applies today: the search folders (with or without subfolders), the
file types, File Name Contains, and a date range on the file's modified date.
The EXIF criteria (date taken, camera, GPS) need an imaging library to read
the tags, and similar-image and text-description searches need their engines;
while they are missing, a ticked criterion is listed in `notApplied` rather
than silently ignored, so a result is never mistaken for a filtered one.

Walking folders is slow I/O, so this runs on SearchWorker's thread; it checks
`shouldStop` between files so a new search can cut an old one short.
"""

from __future__ import annotations

import datetime
import logging
import os
from collections.abc import Callable, Iterator
from pathlib import Path

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import DateSource, SearchParameters
from imageSearchWorkbench.services.fileNamePatternService import fileNameMatches

logger = logging.getLogger(__name__)


def notAppliedYet(parameters: SearchParameters) -> list[str]:
    """The ticked criteria this search cannot apply yet."""
    labels: list[str] = []
    dateExif = parameters.dateExif
    if dateExif.enabled:
        if dateExif.filterByDate and dateExif.dateSource == DateSource.exifTaken:
            labels.append("Date Taken (EXIF)")
        if dateExif.cameraMake:
            labels.append("Camera Make")
        if dateExif.cameraModel:
            labels.append("Camera Model")
        if dateExif.requireGps:
            labels.append("GPS Location")
    if parameters.similarity.enabled:
        labels.append("Similar or Duplicate Images")
    if parameters.textSearch.enabled:
        labels.append("Search by Text Description")
    return labels


def folderKey(path: Path) -> str:
    """A path as Windows compares it: case and separators ignored."""
    return os.path.normcase(os.path.normpath(str(path)))


def keyIsIn(parentKey: str, rootKey: str, includeSubfolders: bool) -> bool:
    if parentKey == rootKey:
        return True
    return includeSubfolders and parentKey.startswith(rootKey.rstrip("\\/") + os.sep)


def isInFolder(image: Path, folder: Path, includeSubfolders: bool) -> bool:
    """Whether a search of `folder` would find `image`'s file there (or below it)."""
    return keyIsIn(folderKey(image.parent), folderKey(folder), includeSubfolders)


def imagesStillIn(images: list[Path], folders: list[Path], includeSubfolders: bool) -> list[Path]:
    """The `images` that one of `folders` still holds, in their order.

    For results whose search folders were changed afterwards: an image stays
    while a folder left in the list (searched as the results were, with or
    without its subfolders) would find it. Decided once per folder the images
    are in, not per image, so 100,000 results take no time.
    """
    roots = [folderKey(folder) for folder in folders]
    held: dict[Path, bool] = {}
    kept: list[Path] = []
    for image in images:
        parent = image.parent
        if parent not in held:
            key = folderKey(parent)
            held[parent] = any(keyIsIn(key, root, includeSubfolders) for root in roots)
        if held[parent]:
            kept.append(image)
    return kept


def candidateFiles(
    folder: Path, includeSubfolders: bool, unreadable: list[Path]
) -> Iterator[Path]:
    """Every file under `folder`, sorted within each folder; unreadable folders are noted."""
    pending = [folder]
    while pending:
        current = pending.pop(0)
        try:
            with os.scandir(current) as entries:
                listed = sorted(entries, key=lambda entry: entry.name.casefold())
        except OSError as error:
            logger.info("Cannot read %s: %s", current, error)
            unreadable.append(current)
            continue
        subfolders: list[Path] = []
        for entry in listed:
            try:
                if entry.is_file():
                    yield Path(entry.path)
                elif includeSubfolders and entry.is_dir(follow_symlinks=False):
                    subfolders.append(Path(entry.path))
            except OSError:
                continue
        pending[:0] = subfolders  # depth first, so a folder's images stay together


def modifiedDate(path: Path) -> datetime.date | None:
    try:
        return datetime.date.fromtimestamp(path.stat().st_mtime)
    except (OSError, ValueError):
        return None


def matches(path: Path, parameters: SearchParameters) -> bool:
    """Whether one file passes every criterion this search applies."""
    if path.suffix.lstrip(".").lower() not in parameters.folder.extensions:
        return False
    dateExif = parameters.dateExif
    if not dateExif.enabled:
        return True
    if not fileNameMatches(path.name, dateExif.fileNameText):
        return False
    if dateExif.filterByDate and dateExif.dateSource == DateSource.fileModified:
        modified = modifiedDate(path)
        if modified is None or not dateExif.fromDate <= modified <= dateExif.toDate:
            return False
    return True


def findImages(
    parameters: SearchParameters,
    shouldStop: Callable[[], bool] = lambda: False,
    limit: int | None = None,
) -> SearchOutcome:
    """The matching images, each once, in folder order; at most `limit` kept."""
    limit = appConfig.maxListedResults if limit is None else limit
    outcome = SearchOutcome(notApplied=notAppliedYet(parameters))
    seen: set[str] = set()
    for folder in parameters.folder.folders:
        for path in candidateFiles(
            folder, parameters.folder.includeSubfolders, outcome.unreadableFolders
        ):
            if shouldStop():
                outcome.stopped = True
                return outcome
            key = os.path.normcase(str(path))
            if key in seen or not matches(path, parameters):
                continue
            seen.add(key)  # overlapping folders must not list an image twice
            outcome.matchedCount += 1
            if len(outcome.images) < limit:
                outcome.images.append(path)
    return outcome
