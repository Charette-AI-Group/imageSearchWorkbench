"""Tests for the Search Parameters tab in words."""

from __future__ import annotations

import datetime
from pathlib import Path

from searchFixtures import withFolder

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    FilterCriteria,
    SearchKind,
    SearchParameters,
)
from imageSearchWorkbench.services import searchSummaryService as service

photos = Path("D:/Pictures/Holidays")


def testWithoutFoldersItSaysWhatIsMissing() -> None:
    assert service.summarize(SearchParameters()) == "Add at least one search folder."


def testOneFolderIsNamedAndTheImagesCounted() -> None:
    assert service.summarize(withFolder(photos), 1307) == (
        "Looks in Holidays and its subfolders (1,307 images) for every image.")


def testSeveralFoldersAreCountedNotNamed() -> None:
    parameters = withFolder(photos)
    parameters.folder.folders.append(Path("E:/Scans"))
    parameters.folder.includeSubfolders = False
    assert service.summarize(parameters) == "Looks in 2 folders for every image."


def testADriveIsNamedInFull() -> None:
    assert service.summarize(withFolder(Path("D:/"))).startswith("Looks in D:\\ ")


def testTheNameAndFiltersAreSaid() -> None:
    parameters = withFolder(photos)
    parameters.fileNameText = "Andy;Andie"
    filters = parameters.filters
    filters.filterByDate = filters.requireGps = True
    filters.fromDate, filters.toDate = datetime.date(2004, 1, 1), datetime.date(2004, 12, 31)
    filters.cameraMake = "Canon"
    assert service.summarize(parameters, 1) == (
        'Looks in Holidays and its subfolders (1 image) for images whose name contains '
        '"Andy" or "Andie", taken 2004-01-01 to 2004-12-31, whose camera make contains '
        '"Canon", with a GPS location.')


def testEachKindIsSaid(tmp_path) -> None:
    parameters = withFolder(photos)
    parameters.kind = SearchKind.duplicates
    assert service.summarize(parameters).endswith("for duplicate images.")

    parameters.kind = SearchKind.similarTo
    parameters.similarity.referenceImage = tmp_path / "beach.jpg"
    assert service.summarize(parameters).endswith("for the 5 images most like beach.jpg.")
    parameters.similarity.maxResults = 1
    assert service.summarize(parameters).endswith("for the image most like beach.jpg.")

    parameters.kind = SearchKind.description
    parameters.textSearch.query = " a red canoe "
    assert service.summarize(parameters).endswith('for images showing "a red canoe".')


def testWhatAKindStillNeedsIsSaidWithoutLookingAtTheDisk() -> None:
    parameters = withFolder(Path("Z:/not/there"))
    parameters.kind = SearchKind.similarTo
    assert service.summarize(parameters) == (
        "Choose the picture to look for, or drop it on this tab.")
    parameters.similarity.referenceImage = Path("Z:/not/there.jpg")
    assert service.summarize(parameters).startswith("Looks in there")


def testEachFilterSaysAnyUntilItIsSet() -> None:
    filters = FilterCriteria()
    for summary in (service.dateSummary(filters), service.cameraSummary(filters),
                    service.locationSummary(filters)):
        assert not summary.isSet
    assert service.dateSummary(filters).text == "Any date"
    assert service.cameraSummary(filters).text == "Any camera"


def testASetFilterSaysWhatItIsSetTo() -> None:
    filters = FilterCriteria(filterByDate=True, dateSource=DateSource.fileModified,
                             fromDate=datetime.date(2004, 1, 1),
                             toDate=datetime.date(2004, 12, 31), requireGps=True)
    assert service.dateSummary(filters) == service.FilterSummary(
        "Modified 2004-01-01 to 2004-12-31", True)
    assert service.locationSummary(filters).isSet


def testTheCameraSaysWhicheverPartsAreGiven() -> None:
    assert service.cameraSummary(FilterCriteria(cameraMake="Canon")).text == (
        'Make contains "Canon"')
    assert service.cameraSummary(FilterCriteria(cameraModel="R6")).text == (
        'Model contains "R6"')
    assert service.cameraSummary(FilterCriteria(cameraMake="Canon", cameraModel="R6")).text == (
        'Make "Canon", model "R6"')
