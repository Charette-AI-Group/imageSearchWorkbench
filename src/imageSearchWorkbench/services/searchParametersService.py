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

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import (
    DateExifCriteria,
    DateSource,
    FolderCriteria,
    SearchParameters,
    SimilarityCriteria,
    SimilarityMethod,
    SimilarityMode,
    TextSearchCriteria,
)
from imageSearchWorkbench.services import settingsService

logger = logging.getLogger(__name__)

settingsKey = "search/lastParameters"

dateSourceLabels = {
    DateSource.exifTaken: "Date Taken (EXIF)",
    DateSource.fileModified: "File Modified",
}
similarityMethodLabels = {
    SimilarityMethod.perceptualHash: "Perceptual Hash",
    SimilarityMethod.aiEmbedding: "AI Image Embeddings",
}


def problemsWith(parameters: SearchParameters) -> list[str]:
    """What stops this search from running, in the order the form shows it."""
    problems: list[str] = []
    folder = parameters.folder
    if not folder.folders:
        problems.append("Add at least one search folder.")
    missing = [str(path) for path in folder.folders if not path.is_dir()]
    if missing:
        problems.append("These folders do not exist: " + ", ".join(missing))
    if not folder.extensions:
        problems.append("List at least one file type to search.")

    dateExif = parameters.dateExif
    if dateExif.enabled and dateExif.filterByDate and dateExif.fromDate > dateExif.toDate:
        problems.append("The From date is after the To date.")

    similarity = parameters.similarity
    if similarity.enabled and similarity.mode == SimilarityMode.similarTo:
        reference = similarity.referenceImage
        if reference is None:
            problems.append("Choose a reference image to find images similar to it.")
        elif not reference.is_file():
            problems.append(f"The reference image does not exist: {reference}")

    text = parameters.textSearch
    if text.enabled and not text.query.strip():
        problems.append("Type a description to search for.")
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
    dateExif = parameters.dateExif
    if dateExif.enabled:
        if dateExif.filterByDate:
            lines.append(
                f"{dateSourceLabels[dateExif.dateSource]} from "
                f"{dateExif.fromDate.isoformat()} to {dateExif.toDate.isoformat()}"
            )
        if dateExif.cameraMake:
            lines.append(f"Camera make contains \"{dateExif.cameraMake}\"")
        if dateExif.cameraModel:
            lines.append(f"Camera model contains \"{dateExif.cameraModel}\"")
        if dateExif.fileNameText:
            lines.append(f"File name contains \"{dateExif.fileNameText}\"")
        if dateExif.requireGps:
            lines.append("Only images with a GPS location")
    similarity = parameters.similarity
    if similarity.enabled:
        method = similarityMethodLabels[similarity.method]
        if similarity.mode == SimilarityMode.duplicates:
            what = "Duplicate images"
        else:
            what = f"Images similar to {similarity.referenceImage}"
        lines.append(f"{what}, {method}, at least {similarity.thresholdPercent}% alike")
    text = parameters.textSearch
    if text.enabled:
        lines.append(
            f"Described as \"{text.query.strip()}\" using {modelNameOf(text)}, "
            f"best {text.maxResults} matches"
        )
    return lines


def fileNameMatches(fileName: str, text: str) -> bool:
    """Whether `fileName` contains `text`, case ignored; an empty `text` matches anything.

    A whole name ("IMG_2041.jpg") and a part of one ("2041", "img_") both work.
    """
    return text.strip().casefold() in fileName.casefold()


def modelNameOf(text: TextSearchCriteria) -> str:
    if text.modelName in appConfig.textSearchModels:
        return text.modelName
    return appConfig.textSearchModels[0]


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
    return SearchParameters(
        folder=build(FolderCriteria, data.get("folder"), {
            "folders": lambda v: [Path(p) for p in v],
            "extensions": tuple,
        }),
        dateExif=build(DateExifCriteria, data.get("dateExif"), {
            "dateSource": DateSource,
            "fromDate": datetime.date.fromisoformat,
            "toDate": datetime.date.fromisoformat,
        }),
        similarity=build(SimilarityCriteria, data.get("similarity"), {
            "mode": SimilarityMode,
            "method": SimilarityMethod,
            "referenceImage": lambda v: Path(v) if v else None,
        }),
        textSearch=build(TextSearchCriteria, data.get("textSearch"), {}),
    )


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
