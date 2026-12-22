"""Finding the image files that match a search.

What it applies today: the search folders (with or without subfolders), the
file types, File Name Contains, and a date range on the file's modified date.
Duplicates, Like an Image and Describe It go on from the images these keep
(services/duplicates/, services/describeIt/). The EXIF criteria (date taken,
camera, GPS) need an imaging library to read the tags; while it is missing, a
criterion asked for is listed in `notApplied` rather than silently ignored, so
a result is never mistaken for a filtered one. A kind of search still being
built goes in `kindsNotAppliedYet`: its card says Coming Soon.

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
from imageSearchWorkbench.models.searchParameters import DateSource, SearchKind, SearchParameters
from imageSearchWorkbench.services.fileNamePatternService import fileNameMatches
from imageSearchWorkbench.services.searchParametersService import kindLabels

logger = logging.getLogger(__name__)


kindsNotAppliedYet: tuple[SearchKind, ...] = ()


def notAppliedYet(parameters: SearchParameters) -> list[str]:
    """The criteria asked for that this search cannot apply yet."""
    labels: list[str] = []
    if parameters.kind in kindsNotAppliedYet:
        labels.append(kindLabels[parameters.kind])
    filters = parameters.filters
    if filters.filterByDate and filters.dateSource == DateSource.exifTaken:
        labels.append("Date Taken (EXIF)")
    if filters.cameraMake:
        labels.append("Camera Make")
    if filters.cameraModel:
        labels.append("Camera Model")
    if filters.requireGps:
        labels.append("GPS Location")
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


def fileSizes(images: list[Path], shouldStop: Callable[[], bool] = lambda: False,
              ) -> dict[Path, int]:
    """Each image's size in bytes; one that cannot be read, gone since, say, is left out."""
    sizes: dict[Path, int] = {}
    for image in images:
        if shouldStop():
            break
        try:
            sizes[image] = image.stat().st_size
        except OSError:
            continue
    return sizes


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


def candidateEntries(
    folder: Path, includeSubfolders: bool, unreadable: list[Path]
) -> Iterator[os.DirEntry[str]]:
    """Every file under `folder`, sorted within each folder; unreadable folders are noted.

    Directory entries rather than paths: on Windows an entry already knows its
    file's size and times, so asking costs nothing more.
    """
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
                    yield entry
                elif includeSubfolders and entry.is_dir(follow_symlinks=False):
                    subfolders.append(Path(entry.path))
            except OSError:
                continue
        pending[:0] = subfolders  # depth first, so a folder's images stay together


def candidateFiles(
    folder: Path, includeSubfolders: bool, unreadable: list[Path]
) -> Iterator[Path]:
    """Every file under `folder`, sorted within each folder; unreadable folders are noted."""
    for entry in candidateEntries(folder, includeSubfolders, unreadable):
        yield Path(entry.path)


def modifiedDate(path: Path) -> datetime.date | None:
    try:
        return datetime.date.fromtimestamp(path.stat().st_mtime)
    except (OSError, ValueError):
        return None


def matches(path: Path, parameters: SearchParameters) -> bool:
    """Whether one file passes every criterion this search applies."""
    if path.suffix.lstrip(".").lower() not in parameters.folder.extensions:
        return False
    if not fileNameMatches(path.name, parameters.fileNameText):
        return False
    filters = parameters.filters
    if filters.filterByDate and filters.dateSource == DateSource.fileModified:
        modified = modifiedDate(path)
        if modified is None or not filters.fromDate <= modified <= filters.toDate:
            return False
    return True


def matchingEntries(
    parameters: SearchParameters,
    outcome: SearchOutcome,
    shouldStop: Callable[[], bool] = lambda: False,
) -> Iterator[os.DirEntry[str]]:
    """Each file the criteria keep, once, in folder order.

    Folders that cannot be read are noted in `outcome`; asked to stop, it
    ends early and marks `outcome` stopped.
    """
    seen: set[str] = set()
    for folder in parameters.folder.folders:
        for entry in candidateEntries(
            folder, parameters.folder.includeSubfolders, outcome.unreadableFolders
        ):
            if shouldStop():
                outcome.stopped = True
                return
            path = Path(entry.path)
            key = os.path.normcase(str(path))
            if key in seen or not matches(path, parameters):
                continue
            seen.add(key)  # overlapping folders must not list an image twice
            yield entry


def findImages(
    parameters: SearchParameters,
    shouldStop: Callable[[], bool] = lambda: False,
    limit: int | None = None,
) -> SearchOutcome:
    """The matching images, each once, in folder order; at most `limit` kept."""
    limit = appConfig.maxListedResults if limit is None else limit
    outcome = SearchOutcome(notApplied=notAppliedYet(parameters))
    for entry in matchingEntries(parameters, outcome, shouldStop):
        outcome.matchedCount += 1
        if len(outcome.images) < limit:
            outcome.images.append(Path(entry.path))
    return outcome
