"""Tests for checking, describing and remembering search parameters."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from searchFixtures import everythingSet, withFolder

from imageSearchWorkbench.models.searchParameters import (
    DateSource,
    SearchKind,
    SearchParameters,
    SimilarityMethod,
)
from imageSearchWorkbench.services import searchParametersService as service


def testAFolderIsAllASearchNeeds(tmp_path) -> None:
    assert service.problemsWith(withFolder(tmp_path)) == []


def testNoFolderIsAProblem() -> None:
    assert service.problemsWith(SearchParameters()) == ["Add at least one search folder."]


def testAMissingFolderIsNamed(tmp_path) -> None:
    gone = tmp_path / "gone"
    problems = service.problemsWith(withFolder(gone))
    assert len(problems) == 1 and str(gone) in problems[0]


def testNoFileTypesIsAProblem(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.folder.extensions = ()
    assert service.problemsWith(parameters) == ["List at least one file type to search."]


def testABackwardDateRangeIsAProblemOnlyWhenFilteringByDate(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.filters.fromDate = datetime.date(2026, 5, 1)
    parameters.filters.toDate = datetime.date(2026, 1, 1)
    assert service.problemsWith(parameters) == []

    parameters.filters.filterByDate = True
    assert service.problemsWith(parameters) == ["The From date is after the To date."]


def testLikeAnImageNeedsAnImageThatExists(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.kind = SearchKind.similarTo
    assert service.problemsWith(parameters) == [
        "Choose the picture to look for, or drop it on this tab."]

    parameters.similarity.referenceImage = tmp_path / "missing.jpg"
    assert "does not exist" in service.problemsWith(parameters)[0]

    (tmp_path / "found.jpg").write_bytes(b"")
    parameters.similarity.referenceImage = tmp_path / "found.jpg"
    assert service.problemsWith(parameters) == []


def testDuplicatesNeedNoImage(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.kind = SearchKind.duplicates
    assert service.problemsWith(parameters) == []


def testDescribeItNeedsADescription(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.kind = SearchKind.description
    parameters.textSearch.query = "   "
    assert service.problemsWith(parameters) == ["Type a description to search for."]


def testOnlyTheChosenKindIsChecked(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.textSearch.query = ""  # Describe It is not the kind chosen
    parameters.similarity.referenceImage = None  # nor is Like an Image
    assert service.problemsWith(parameters) == []


def testTheFormAloneCanBeCheckedWithoutTouchingTheDisk(tmp_path) -> None:
    """For the sentence beside Start Search, which follows every keystroke."""
    parameters = withFolder(tmp_path / "gone")
    parameters.kind = SearchKind.similarTo
    parameters.similarity.referenceImage = tmp_path / "missing.jpg"
    assert len(service.problemsWith(parameters)) == 2
    assert service.problemsWith(parameters, checkDisk=False) == []


def testFoldersAreListedInPathOrder() -> None:
    archives = Path("D:/OneDrive/pictures/Archives")
    years = [archives / year for year in ("2000", "2004", "2001", "2002", "2003")]
    assert service.sortFolders(years) == [archives / str(year) for year in range(2000, 2005)]


def testFolderNumbersCountAsNumbers() -> None:
    folders = [Path("D:/scans/Box 10"), Path("D:/scans/Box 2"), Path("D:/scans/Box 1")]
    assert [folder.name for folder in service.sortFolders(folders)] == ["Box 1", "Box 2", "Box 10"]


def testFolderCaseIsIgnoredAndSubfoldersFollowTheirFolder() -> None:
    folders = [Path("D:/photos-old"), Path("d:/Photos/trips"), Path("D:/photos")]
    assert service.sortFolders(folders) == [
        Path("D:/photos"), Path("d:/Photos/trips"), Path("D:/photos-old")]


def testExtensionsAreCleanedUp() -> None:
    assert service.parseExtensions(" JPG, .png;tif,, jpg ") == ("jpg", "png", "tif")


def testDescribeListsOnlyTheCriteriaInUse(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    assert len(service.describe(parameters)) == 2  # folders and file types

    parameters.kind = SearchKind.description
    parameters.textSearch.query = "a red canoe"
    lines = service.describe(parameters)
    assert len(lines) == 3
    assert "a red canoe" in lines[-1]
    assert lines[-1] == 'Images showing "a red canoe", the best 50 matches'

    parameters.textSearch.maxResults = 1
    assert service.describe(parameters)[-1] == 'Images showing "a red canoe", the best match'


def testDescribeSaysEveryFilterSet(tmp_path) -> None:
    lines = service.describe(everythingSet(tmp_path))
    assert 'File name contains "IMG_20"' in lines
    assert any(line.startswith("Images like") and line.endswith("77 % alike, at most 8 images")
               for line in lines)
    assert "File Modified from 2020-02-03 to 2021-04-05" in lines
    assert 'Camera make contains "Canon"' in lines
    assert 'Camera model contains "EOS R6"' in lines
    assert "Only images with a GPS location" in lines


def testParametersSurviveARestart(tmp_path) -> None:
    parameters = everythingSet(tmp_path)
    service.saveParameters(parameters)
    assert service.loadParameters() == parameters


def testNothingSavedGivesTheDefaults() -> None:
    assert service.loadParameters() == SearchParameters()


def testAnOlderSaveMissingNewOptionsStillLoads(tmp_path) -> None:
    """Options added later must not break the settings of the session before."""
    stored = json.dumps({"folder": {"folders": [str(tmp_path)], "retired": 1}})
    loaded = service.fromJson(stored)
    assert loaded.folder.folders == [tmp_path]
    assert loaded.similarity == SearchParameters().similarity


def testAnUnreadableValueFallsBackToItsDefault() -> None:
    stored = json.dumps({"kind": "nonsense",
                         "similarity": {"likeMethod": "nonsense", "thresholdPercent": 60}})
    loaded = service.fromJson(stored)
    assert loaded.kind == SearchKind.anything
    assert loaded.similarity.likeMethod == SimilarityMethod.croppedCopy
    assert loaded.similarity.thresholdPercent == 60


def testASaveWithOneMethodForBothKindsGivesEachItsOwn() -> None:
    def methodsFrom(similarity: dict) -> tuple[SimilarityMethod, SimilarityMethod]:
        loaded = service.fromJson(json.dumps({"kind": "similarTo", "similarity": similarity}))
        return loaded.similarity.duplicatesMethod, loaded.similarity.likeMethod

    byHash, byAi = SimilarityMethod.perceptualHash, SimilarityMethod.aiEmbedding
    defaults = (byHash, SimilarityMethod.croppedCopy)
    assert methodsFrom({"method": "perceptualHash"}) == defaults  # it was never a choice
    assert methodsFrom({"method": "croppedCopy"}) == defaults
    assert methodsFrom({"method": "aiEmbedding"}) == (byAi, byAi)
    assert methodsFrom({"duplicatesMethod": "aiEmbedding", "likeMethod": "perceptualHash"}) == (
        byAi, byHash)


def testMaximumResultsIsFiveUntilSetAndOnlyACountIsTaken() -> None:
    assert SearchParameters().similarity.maxResults == 5
    for unreadable in (0, -3, "12", 2.5, True, None):
        stored = json.dumps({"similarity": {"maxResults": unreadable}})
        assert service.fromJson(stored).similarity.maxResults == 5, unreadable
    stored = json.dumps({"similarity": {"maxResults": 40}})
    assert service.fromJson(stored).similarity.maxResults == 40


def testACorruptSaveGivesTheDefaults() -> None:
    from imageSearchWorkbench.services import settingsService

    settingsService.writeValue(service.settingsKey, "{not json")
    assert service.loadParameters() == SearchParameters()


def testTheFileNameTextIsDescribedOnlyWhenGiven(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    assert not any("File name" in line for line in service.describe(parameters))

    parameters.fileNameText = "2041"
    assert 'File name contains "2041"' in service.describe(parameters)

    parameters.fileNameText = " ; "  # nothing but separators: no criterion
    assert not any("File name" in line for line in service.describe(parameters))


# A save from the form of ticked sections, before the three steps.
def tickedSave(dateExif: dict, similarity: dict | None = None,
               textSearch: dict | None = None) -> str:
    return json.dumps({"folder": {"folders": ["D:/photos"]}, "dateExif": dateExif,
                       "similarity": similarity or {}, "textSearch": textSearch or {}})


def testATickedDateAndExifSectionKeepsItsNameAndFilters() -> None:
    loaded = service.fromJson(tickedSave({
        "enabled": True, "fileNameText": "Andy;Andie", "cameraMake": "Canon",
        "filterByDate": True, "dateSource": "fileModified",
        "fromDate": "2004-01-01", "toDate": "2004-12-31", "requireGps": True}))
    assert loaded.fileNameText == "Andy;Andie"
    filters = loaded.filters
    assert filters.cameraMake == "Canon" and filters.requireGps and filters.filterByDate
    assert filters.dateSource == DateSource.fileModified
    assert filters.fromDate == datetime.date(2004, 1, 1)
    assert loaded.kind == SearchKind.anything


def testAnUntickedSectionLoadsAsTheSearchItRan() -> None:
    """Its values were greyed out and not applied, so they stay out."""
    loaded = service.fromJson(tickedSave({
        "enabled": False, "fileNameText": "Andy", "cameraMake": "Canon",
        "filterByDate": True, "requireGps": True}))
    assert loaded.fileNameText == ""
    assert loaded.filters.cameraMake == ""
    assert not loaded.filters.filterByDate and not loaded.filters.requireGps


def testTheTickedSearchSectionBecomesTheKind() -> None:
    def kindOf(similarity: dict, textSearch: dict) -> SearchKind:
        return service.fromJson(tickedSave({}, similarity, textSearch)).kind

    assert kindOf({"enabled": True, "mode": "duplicates"}, {}) == SearchKind.duplicates
    assert kindOf({"enabled": True, "mode": "similarTo"}, {}) == SearchKind.similarTo
    assert kindOf({"enabled": False}, {"enabled": True}) == SearchKind.description
    assert kindOf({"enabled": False, "mode": "similarTo"}, {}) == SearchKind.anything


def testTheOptionsOfTheOldSectionsCarryOver() -> None:
    loaded = service.fromJson(tickedSave(
        {}, {"enabled": True, "referenceImage": "D:/ref.jpg", "method": "aiEmbedding",
             "thresholdPercent": 70},
        {"query": "dog", "maxResults": 9}))
    assert loaded.similarity.referenceImage == Path("D:/ref.jpg")
    assert loaded.similarity.likeMethod == SimilarityMethod.aiEmbedding
    assert loaded.similarity.thresholdPercent == 70
    assert loaded.textSearch.query == "dog" and loaded.textSearch.maxResults == 9


def testOnlySearchesComparingWhatImagesShowNeedThemDescribed() -> None:
    needsImageIndex = service.needsImageIndex
    byHash, byAi = SimilarityMethod.perceptualHash, SimilarityMethod.aiEmbedding
    assert not needsImageIndex(SearchKind.anything, byAi)
    assert not needsImageIndex(SearchKind.duplicates, byHash)
    assert needsImageIndex(SearchKind.duplicates, byAi)
    assert not needsImageIndex(SearchKind.similarTo, byHash)
    assert not needsImageIndex(SearchKind.similarTo, SimilarityMethod.croppedCopy)
    assert needsImageIndex(SearchKind.similarTo, byAi)
    assert needsImageIndex(SearchKind.description, byHash)
