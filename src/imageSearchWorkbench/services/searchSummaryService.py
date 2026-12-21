"""The Search Parameters tab in words, as it is being filled in.

A sentence on the status bar says what the search will do - or, while the
form cannot run yet, what it still needs. Each filter of Narrow It Down is
folded into a line saying what it is set to. Both follow every change, so
nothing here touches the disk: whether a folder still exists is checked when
the search starts (`problemsWith`).
"""

from __future__ import annotations

from dataclasses import dataclass

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    FilterCriteria,
    FolderCriteria,
    SearchKind,
    SearchParameters,
    SimilarityCriteria,
)
from imageSearchWorkbench.services.fileNamePatternService import quotedAlternatives
from imageSearchWorkbench.services.nameCountService import imagesText
from imageSearchWorkbench.services.searchParametersService import problemsWith


@dataclass(frozen=True)
class FilterSummary:
    text: str
    isSet: bool  # False: the filter leaves every image in


def dateSummary(filters: FilterCriteria) -> FilterSummary:
    if not filters.filterByDate:
        return FilterSummary("Any date", False)
    verb = "Taken" if filters.dateSource == DateSource.exifTaken else "Modified"
    return FilterSummary(
        f"{verb} {filters.fromDate.isoformat()} to {filters.toDate.isoformat()}", True)


def cameraSummary(filters: FilterCriteria) -> FilterSummary:
    make, model = filters.cameraMake, filters.cameraModel
    if make and model:
        return FilterSummary(f'Make "{make}", model "{model}"', True)
    if make:
        return FilterSummary(f'Make contains "{make}"', True)
    if model:
        return FilterSummary(f'Model contains "{model}"', True)
    return FilterSummary("Any camera", False)


def locationSummary(filters: FilterCriteria) -> FilterSummary:
    if filters.requireGps:
        return FilterSummary("Only images with a GPS location", True)
    return FilterSummary("With or without a GPS location", False)


def summarize(parameters: SearchParameters, totalImages: int | None = None) -> str:
    """What Start Search will do, in a sentence; or the first thing it still needs.

    `totalImages` is how many image files the search folders hold, once counted.
    """
    problems = problemsWith(parameters, checkDisk=False)
    if problems:
        return problems[0]
    return (f"Looks in {wherePart(parameters.folder, totalImages)} "
            f"for {whatPart(parameters)}.")


def wherePart(folder: FolderCriteria, totalImages: int | None) -> str:
    count = len(folder.folders)
    # Its name is enough: the whole path is in the list just above.
    place = (folder.folders[0].name or str(folder.folders[0])) if count == 1 else f"{count} folders"
    if folder.includeSubfolders:
        place += " and its subfolders" if count == 1 else " and their subfolders"
    if totalImages is not None:
        place += f" ({imagesText(totalImages)})"
    return place


def whatPart(parameters: SearchParameters) -> str:
    clauses = [clause for clause in (nameClause(parameters.fileNameText),
                                     *filterClauses(parameters.filters)) if clause]
    match parameters.kind:
        case SearchKind.duplicates:
            subject = "duplicate images"
        case SearchKind.similarTo:
            subject = mostAlikePart(parameters.similarity)
        case SearchKind.description:
            subject = f'images showing "{parameters.textSearch.query.strip()}"'
        case _:
            subject = "images" if clauses else "every image"
    return ", ".join([subject + (" " + clauses[0] if clauses else ""), *clauses[1:]])


def mostAlikePart(similarity: SimilarityCriteria) -> str:
    """Like an Image: how many it lists, as it lists the most alike first."""
    reference = similarity.referenceImage
    name = reference.name if reference else "an image"
    if similarity.maxResults == 1:
        return f"the image most like {name}"
    return f"the {similarity.maxResults:,} images most like {name}"


def nameClause(fileNameText: str) -> str:
    quoted = quotedAlternatives(fileNameText)
    return f"whose name contains {quoted}" if quoted else ""


def filterClauses(filters: FilterCriteria) -> list[str]:
    clauses: list[str] = []
    if filters.filterByDate:
        verb = "taken" if filters.dateSource == DateSource.exifTaken else "modified"
        clauses.append(
            f"{verb} {filters.fromDate.isoformat()} to {filters.toDate.isoformat()}")
    if filters.cameraMake:
        clauses.append(f'whose camera make contains "{filters.cameraMake}"')
    if filters.cameraModel:
        clauses.append(f'whose camera model contains "{filters.cameraModel}"')
    if filters.requireGps:
        clauses.append("with a GPS location")
    return clauses
