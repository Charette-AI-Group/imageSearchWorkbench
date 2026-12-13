"""Tests for checking, describing and remembering search parameters."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from searchFixtures import everythingSet, withFolder

from imageSearchWorkbench import appConfig
from imageSearchWorkbench.models.searchParameters import (
    SearchParameters,
    SimilarityMode,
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
    parameters.dateExif.fromDate = datetime.date(2026, 5, 1)
    parameters.dateExif.toDate = datetime.date(2026, 1, 1)
    parameters.dateExif.enabled = True
    assert service.problemsWith(parameters) == []

    parameters.dateExif.filterByDate = True
    assert service.problemsWith(parameters) == ["The From date is after the To date."]


def testSimilarToNeedsAReferenceImageThatExists(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.similarity.enabled = True
    parameters.similarity.mode = SimilarityMode.similarTo
    assert "reference image" in service.problemsWith(parameters)[0]

    parameters.similarity.referenceImage = tmp_path / "missing.jpg"
    assert "does not exist" in service.problemsWith(parameters)[0]

    (tmp_path / "found.jpg").write_bytes(b"")
    parameters.similarity.referenceImage = tmp_path / "found.jpg"
    assert service.problemsWith(parameters) == []


def testDuplicatesNeedNoReferenceImage(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.similarity.enabled = True
    assert service.problemsWith(parameters) == []


def testTextSearchNeedsADescription(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.textSearch.enabled = True
    parameters.textSearch.query = "   "
    assert service.problemsWith(parameters) == ["Type a description to search for."]


def testADisabledCriterionIsNotChecked(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.textSearch.query = ""
    parameters.similarity.mode = SimilarityMode.similarTo
    assert service.problemsWith(parameters) == []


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

    parameters.textSearch.enabled = True
    parameters.textSearch.query = "a red canoe"
    lines = service.describe(parameters)
    assert len(lines) == 3
    assert "a red canoe" in lines[-1]
    assert appConfig.textSearchModels[0] in lines[-1]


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
    stored = json.dumps({"similarity": {"mode": "nonsense", "thresholdPercent": 60}})
    loaded = service.fromJson(stored)
    assert loaded.similarity.mode == SimilarityMode.duplicates
    assert loaded.similarity.thresholdPercent == 60


def testACorruptSaveGivesTheDefaults() -> None:
    from imageSearchWorkbench.services import settingsService

    settingsService.writeValue(service.settingsKey, "{not json")
    assert service.loadParameters() == SearchParameters()


def testAFileNameMatchesWholeOrInPartWithCaseIgnored() -> None:
    matches = service.fileNameMatches
    assert matches("IMG_2041.jpg", "IMG_2041.jpg")  # the whole name
    assert matches("IMG_2041.jpg", "2041")  # part of it
    assert matches("IMG_2041.jpg", "img_20")  # case ignored
    assert matches("IMG_2041.jpg", " 2041 ")  # stray spaces typed around it
    assert not matches("IMG_2041.jpg", "2042")


def testAnEmptyFileNameTextMatchesAnything() -> None:
    assert service.fileNameMatches("anything.png", "")


def testTheFileNameTextIsDescribedOnlyWhenGiven(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    parameters.dateExif.enabled = True
    assert not any("File name" in line for line in service.describe(parameters))

    parameters.dateExif.fileNameText = "2041"
    assert 'File name contains "2041"' in service.describe(parameters)


def testASaveFromBeforeTheFileNameFieldStillLoads(tmp_path) -> None:
    stored = json.dumps({"dateExif": {"enabled": True, "cameraMake": "Canon"}})
    loaded = service.fromJson(stored)
    assert loaded.dateExif.cameraMake == "Canon"
    assert loaded.dateExif.fileNameText == ""
