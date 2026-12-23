"""Checking, describing and remembering search parameters.

No widgets here: the Search Parameters tab gathers a SearchParameters and hands
it over; this decides whether it can run and keeps it for the next session.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import logging
import re
from pathlib import Path
from typing import Any

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    FilterCriteria,
    FolderCriteria,
    SearchKind,
    SearchParameters,
    SimilarityCriteria,
    SimilarityMethod,
    TextSearchCriteria,
)
from imageSearchWorkbench.services import settingsService
from imageSearchWorkbench.services.fileNamePatternService import describeFileNameText

logger = logging.getLogger(__name__)

settingsKey = "search/lastParameters"

dateSourceLabels = {
    DateSource.exifTaken: "Date Taken (EXIF)",
    DateSource.fileModified: "File Modified",
}
# The kinds of search, by the names the Search Parameters tab gives them.
kindLabels = {
    SearchKind.anything: "Anything",
    SearchKind.duplicates: "Duplicates",
    SearchKind.similarTo: "Like an Image",
    SearchKind.description: "Describe It",
}

similarityMethodLabels = {
    SimilarityMethod.perceptualHash: "Perceptual Hash",
    SimilarityMethod.aiEmbedding: "AI Image Embeddings",
    SimilarityMethod.croppedCopy: "Cropped or Printed Copy",
}
# The methods each kind of search offers, in order; the first is its default. Cropped or
# Printed Copy takes seconds for one picture, so comparing every image with every other by
# it, as Duplicates does, would take hours.
methodsOffered = {
    SearchKind.duplicates: (SimilarityMethod.perceptualHash, SimilarityMethod.aiEmbedding),
    SearchKind.similarTo: (SimilarityMethod.croppedCopy, SimilarityMethod.aiEmbedding,
                           SimilarityMethod.perceptualHash),
}


def problemsWith(parameters: SearchParameters, checkDisk: bool = True) -> list[str]:
    """What stops this search from running, in the order the form shows it.

    With `checkDisk` False, only what the form itself says is checked: no
    folder or file is looked for, so it can run on every keystroke.
    """
    problems: list[str] = []
    folder = parameters.folder
    if not folder.folders:
        problems.append("Add at least one search folder.")
    if checkDisk:
        missing = [str(path) for path in folder.folders if not path.is_dir()]
        if missing:
            problems.append("These folders do not exist: " + ", ".join(missing))
    if not folder.extensions:
        problems.append("List at least one file type to search.")

    if parameters.kind == SearchKind.similarTo:
        reference = parameters.similarity.referenceImage
        if reference is None:
            problems.append("Choose the picture to look for, or drop it on this tab.")
        elif checkDisk and not reference.is_file():
            problems.append(f"The picture to look for does not exist: {reference}")
    if parameters.kind == SearchKind.description and not parameters.textSearch.query.strip():
        problems.append("Type a description to search for.")

    filters = parameters.filters
    if filters.filterByDate and filters.fromDate > filters.toDate:
        problems.append("The From date is after the To date.")
    return problems


def parseExtensions(text: str) -> tuple[str, ...]:
    """'JPG, .png;tif' -> ('jpg', 'png', 'tif'), duplicates dropped, order kept."""
    cleaned = (part.strip().lstrip(".").lower() for part in text.replace(";", ",").split(","))
    return tuple(dict.fromkeys(part for part in cleaned if part))


def folderSortKey(folder: Path) -> tuple[tuple[object, ...], ...]:
    """The order search folders are listed in: by path, as people read it.

    Compared folder by folder, so a folder comes just before its subfolders;
    case is ignored, and numbers count as numbers, so 2 comes before 10.
    """
    return tuple(tuple(int(piece) if piece.isdigit() else piece
                       for piece in re.split(r"(\d+)", part.casefold()))
                 for part in folder.parts)


def sortFolders(folders: list[Path]) -> list[Path]:
    return sorted(folders, key=folderSortKey)


def describe(parameters: SearchParameters) -> list[str]:
    """One line per criterion in use, for the Search Results tab."""
    folder = parameters.folder
    scope = "and their subfolders" if folder.includeSubfolders else "only (no subfolders)"
    lines = [
        f"Folders: {', '.join(str(p) for p in folder.folders) or '(none)'} {scope}",
        f"File types: {', '.join(folder.extensions)}",
    ]
    if describeFileNameText(parameters.fileNameText):
        lines.append(describeFileNameText(parameters.fileNameText))
    kindLine = describeKind(parameters)
    if kindLine:
        lines.append(kindLine)
    filters = parameters.filters
    if filters.filterByDate:
        lines.append(
            f"{dateSourceLabels[filters.dateSource]} from "
            f"{filters.fromDate.isoformat()} to {filters.toDate.isoformat()}"
        )
    if filters.cameraMake:
        lines.append(f"Camera make contains \"{filters.cameraMake}\"")
    if filters.cameraModel:
        lines.append(f"Camera model contains \"{filters.cameraModel}\"")
    if filters.requireGps:
        lines.append("Only images with a GPS location")
    return lines


def needsImageIndex(kind: SearchKind, method: SimilarityMethod) -> bool:
    """Whether this kind of search compares what images show, so needs them described first.

    Describe It always does; Duplicates and Like an Image only by AI, since
    the other methods read the images themselves, during the search.
    """
    if kind in (SearchKind.duplicates, SearchKind.similarTo):
        return method == SimilarityMethod.aiEmbedding
    return kind == SearchKind.description


def describeKind(parameters: SearchParameters) -> str:
    """What the images must look like, in a line; empty when they may look like anything."""
    similarity = parameters.similarity
    alike = f"at least {similarity.thresholdPercent} % alike"
    match parameters.kind:
        case SearchKind.duplicates:
            return (f"Duplicate images, {similarityMethodLabels[similarity.duplicatesMethod]}, "
                    f"{alike}")
        case SearchKind.similarTo:
            return (f"Images like {similarity.referenceImage}, "
                    f"{similarityMethodLabels[similarity.likeMethod]}, {alike}, "
                    f"at most {similarity.maxResults} "
                    f"{'image' if similarity.maxResults == 1 else 'images'}")
        case SearchKind.description:
            text = parameters.textSearch
            return (f"Images showing \"{text.query.strip()}\", the best "
                    f"{matchesText(text.maxResults)}")
    return ""


def matchesText(count: int) -> str:
    return "match" if count == 1 else f"{count:,} matches"


# ------------------------------------------------------------ persistence --


def toJson(parameters: SearchParameters) -> str:
    return json.dumps(dataclasses.asdict(parameters), default=jsonValue)


def jsonValue(value: object) -> object:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime.date):
        return value.isoformat()
    raise TypeError(f"Cannot store {type(value).__name__}")


def fromJson(text: str) -> SearchParameters:
    """Anything missing or unreadable falls back to its default, field by field.

    Older settings files lack the options added since, and must still load.
    """
    data = json.loads(text)
    if "kind" not in data:
        data = fromTickedSections(data)
    parameters = SearchParameters(
        folder=build(FolderCriteria, data.get("folder"), {
            "folders": lambda v: [Path(p) for p in v],
            "extensions": tuple,
        }),
        filters=build(FilterCriteria, data.get("filters"), {
            "dateSource": DateSource,
            "fromDate": datetime.date.fromisoformat,
            "toDate": datetime.date.fromisoformat,
        }),
        similarity=build(SimilarityCriteria, withMethodOfEachKind(data.get("similarity")), {
            "duplicatesMethod": SimilarityMethod,
            "likeMethod": SimilarityMethod,
            "referenceImage": lambda v: Path(v) if v else None,
            "maxResults": positiveCount,
        }),
        textSearch=build(TextSearchCriteria, data.get("textSearch"), {}),
    )
    fileNameText = data.get("fileNameText")
    if isinstance(fileNameText, str):
        parameters.fileNameText = fileNameText
    try:
        parameters.kind = SearchKind(data.get("kind"))
    except ValueError:
        logger.warning("Ignoring unreadable saved value for kind")
    return parameters


def fromTickedSections(data: dict[str, Any]) -> dict[str, Any]:
    """A save from the form of ticked sections, in the shape of the three steps.

    Then, Date and EXIF Data held File Name Contains, and its criteria applied
    only while it was ticked; the first ticked of Similar or Duplicate Images
    and Search by Text Description says what kind of search it was.
    """
    dateExif = data.get("dateExif")
    dateExif = dict(dateExif) if isinstance(dateExif, dict) else {}
    ticked = dateExif.get("enabled") is True
    similarity = data.get("similarity") if isinstance(data.get("similarity"), dict) else {}
    textSearch = data.get("textSearch") if isinstance(data.get("textSearch"), dict) else {}
    if similarity.get("enabled") is True:
        kind = (SearchKind.similarTo if similarity.get("mode") == "similarTo"
                else SearchKind.duplicates)
    elif textSearch.get("enabled") is True:
        kind = SearchKind.description
    else:
        kind = SearchKind.anything
    if not ticked:
        for name, unset in (("filterByDate", False), ("cameraMake", ""),
                            ("cameraModel", ""), ("requireGps", False)):
            dateExif[name] = unset
    return {**data, "kind": kind.value, "filters": dateExif,
            "fileNameText": dateExif.get("fileNameText", "") if ticked else ""}


def withMethodOfEachKind(similarity: Any) -> Any:
    """A save from when Duplicates and Like an Image shared one method, with one for each.

    Only AI Image Embeddings is carried over: Perceptual Hash was what everyone had
    who chose nothing, so each kind starts with its own default.
    """
    if (isinstance(similarity, dict) and "likeMethod" not in similarity
            and similarity.get("method") == SimilarityMethod.aiEmbedding):
        return {**similarity, "duplicatesMethod": similarity["method"],
                "likeMethod": similarity["method"]}
    return similarity


def positiveCount(value: Any) -> int:
    """A saved count of at least 1; anything else is unreadable, so the default is kept."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"not a count: {value!r}")
    return value


def build(kind: type, values: Any, converters: dict[str, Any]) -> Any:
    instance = kind()
    if not isinstance(values, dict):
        return instance
    for item in dataclasses.fields(kind):
        if item.name not in values:
            continue
        try:
            raw = values[item.name]
            convert = converters.get(item.name)
            setattr(instance, item.name, convert(raw) if convert else raw)
        except (TypeError, ValueError):
            logger.warning("Ignoring unreadable saved value for %s", item.name)
    return instance


def saveParameters(parameters: SearchParameters) -> None:
    settingsService.writeValue(settingsKey, toJson(parameters))


def loadParameters() -> SearchParameters:
    stored = settingsService.openSettings().value(settingsKey, "")
    if not stored:
        return SearchParameters()
    try:
        return fromJson(str(stored))
    except (ValueError, AttributeError):
        logger.warning("Saved search parameters are unreadable; starting fresh")
        return SearchParameters()
