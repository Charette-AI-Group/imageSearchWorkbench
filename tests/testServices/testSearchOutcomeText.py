"""Tests for what a search found, in words."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.models.searchParameters import SimilarityMethod
from imageSearchWorkbench.services.searchOutcomeText import (
    cropNote,
    deletedNote,
    deletedStatus,
    describeHint,
    leftOutNotes,
    noneLeftStatus,
    outcomeStatus,
    sizeText,
    takenOffNote,
    takenOffStatus,
)


def testLikeAnImageSaysHowAlikeAndToWhat() -> None:
    outcome = SearchOutcome(images=[Path("a.jpg"), Path("b.jpg")], matchedCount=2,
                            reference=Path("C:/new/Beach.jpg"), alike=[100, 96],
                            thresholdPercent=90, compared=40)
    assert outcomeStatus(outcome) == (
        "Found 2 images at least 90 % like Beach.jpg, the most alike first.")


def testLikeAnImageCutByMaximumResultsSaysHowManyAreListed() -> None:
    outcome = SearchOutcome(images=[Path("a.jpg"), Path("b.jpg")], matchedCount=7,
                            reference=Path("Beach.jpg"), alike=[100, 96], thresholdPercent=90)
    assert outcomeStatus(outcome) == (
        "Found 7 images at least 90 % like Beach.jpg; the 2 most alike are listed.")
    assert leftOutNotes(outcome) == [
        "5 more images at least 90 % alike are not listed: Maximum Results, under More "
        "Options on the Search Parameters tab, sets how many are."]

    outcome.images, outcome.alike, outcome.matchedCount = [Path("a.jpg")], [100], 2
    assert outcomeStatus(outcome) == (
        "Found 2 images at least 90 % like Beach.jpg; only the most alike is listed.")
    assert leftOutNotes(outcome)[0].startswith("1 more image at least 90 % alike is not")


def testLikeAnImageFindingNoneSaysHowManyWereCompared() -> None:
    outcome = SearchOutcome(reference=Path("Beach.jpg"), thresholdPercent=90, compared=6234)
    assert outcomeStatus(outcome) == (
        "No image at least 90 % like Beach.jpg among the 6,234 images compared.")


def testFindingNoneByHashPointsToTheMethodForPrints() -> None:
    outcome = SearchOutcome(reference=Path("Scan.jpg"), thresholdPercent=90, compared=6234,
                            method=SimilarityMethod.perceptualHash)
    assert leftOutNotes(outcome) == [cropNote] and "Cropped or Printed Copy" in cropNote
    outcome.method = SimilarityMethod.croppedCopy  # it was that one
    assert leftOutNotes(outcome) == []
    found = SearchOutcome(reference=Path("Scan.jpg"), images=[Path("a.jpg")], alike=[95],
                          matchedCount=1, compared=10, method=SimilarityMethod.perceptualHash)
    assert leftOutNotes(found) == []


def testThePictureItselfInTheFoldersIsSaid() -> None:
    outcome = SearchOutcome(reference=Path("C:/photos/Beach.jpg"), referenceInFolders=True)
    assert leftOutNotes(outcome) == [
        "Beach.jpg itself is in the search folders, so it is not listed."]


def testASearchThatCouldNotRunSaysSo() -> None:
    outcome = SearchOutcome(reference=Path("Beach.jpg"), failure="It could not be read.")
    assert outcomeStatus(outcome) == "The search could not run."


def testDuplicatesAreCountedByGroupAndImage() -> None:
    outcome = SearchOutcome(images=[Path(f"{n}.jpg") for n in range(5)], matchedCount=5,
                            duplicates=True, groupOf=[1, 1, 1, 2, 2], compared=40)
    assert outcomeStatus(outcome) == "Found 2 groups of duplicates, 5 images in all."


def testNoDuplicatesSaysHowManyWereCompared() -> None:
    outcome = SearchOutcome(duplicates=True, compared=1)
    assert outcomeStatus(outcome) == "No duplicates among the 1 image compared."


def testImagesLeftOutAreSaidWithWhatToDo() -> None:
    outcome = SearchOutcome(duplicates=True, notDescribed=12, unreadableImages=1)
    assert leftOutNotes(outcome) == [
        "12 images not compared, as not indexed yet: Index Images, on the Search "
        "Parameters tab, indexes them.",
        "1 file not compared, as it cannot be read as pictures."]


def testCopiesLeftAloneAreSaidWithThoseTakenOff() -> None:
    assert takenOffNote(3, 0, 7) == (
        "3 were taken off with folders removed from the search folders; 7 left.")
    assert takenOffNote(1, 2, 4) == (
        "1 was taken off with folders removed from the search folders, and 2 images with "
        "no copy left in the rest were taken off too; 4 left.")


def testASizeIsGivenAsFileExplorerGivesIt() -> None:
    assert sizeText(0) == "0 KB"
    assert sizeText(1) == "1 KB"  # rounded up, never to nothing
    assert sizeText(1024) == "1 KB"
    assert sizeText(1025) == "2 KB"
    assert sizeText(2_516_582) == "2,458 KB"  # 2,457.6 KB
    assert sizeText(26_214_400) == "25,600 KB"  # 25 MB, still in KB


def testImagesDeletedAreSaidWithTheirLoneCopies() -> None:
    assert deletedNote(1, 0, 7) == "1 was moved to the Recycle Bin; 7 left."
    assert deletedNote(2, 1, 12) == (
        "2 were moved to the Recycle Bin, and 1 image with no copy left was taken off the "
        "list too; 12 left.")
    assert deletedStatus("a.jpg") == "Moved a.jpg to the Recycle Bin."
    assert deletedStatus("a.jpg", "b.jpg") == (
        "Moved a.jpg to the Recycle Bin, and took b.jpg off the list, as it has no copy left.")


def testTheStatusBarSaysHowManyWereTakenOffAndHowManyAreLeft() -> None:
    assert takenOffStatus(1, 0, 2) == (
        "1 image from removed folders taken off the search results; 2 left.")
    assert takenOffStatus(1_200, 3, 40) == (
        "1,200 images from removed folders, and 3 with no copy left, taken off the search "
        "results; 40 left.")


def testWithNoImageLeftTheStatusBarSaysTheResultsWereCleared() -> None:
    assert noneLeftStatus(1_717) == (
        "None of the 1,717 images found are in the search folders now, so the search results "
        "were cleared.")
    assert noneLeftStatus(1) == (
        "The image found is not in the search folders now, so the search results were cleared.")
    assert noneLeftStatus(0) == (  # the search found nothing: there were none to take off
        "The search folders have changed, so the results of the last search were cleared.")


def described(listed: int, compared: int, **fields) -> SearchOutcome:
    images = [Path(f"{number}.jpg") for number in range(listed)]
    return SearchOutcome(images=images, matchedCount=listed, query="a red canoe",
                         compared=compared, **fields)


def testDescribeItSaysHowManyOfThoseComparedAreListed() -> None:
    outcome = described(50, 1190)
    assert outcomeStatus(outcome) == (
        'The 50 images that best match "a red canoe", of 1,190 compared, the best first.')
    assert leftOutNotes(outcome) == [
        "1,140 more images that match less well are not listed: Maximum Results, under "
        "More Options on the Search Parameters tab, sets how many are."]
    assert "1 more image that matches less well is not listed" in leftOutNotes(
        described(1, 2))[0]


def testDescribeItSaysWhenAllWereListed() -> None:
    assert outcomeStatus(described(12, 12)) == (
        'All 12 images compared, the best match for "a red canoe" first.')
    assert outcomeStatus(described(1, 1)) == (
        'Only one image could be compared with "a red canoe".')
    assert outcomeStatus(described(1, 30)) == (
        'The image that best matches "a red canoe", of 30 compared.')
    assert leftOutNotes(described(12, 12)) == []


def testDescribeItWithNothingIndexedSaysSoAndHowToIndex() -> None:
    outcome = described(0, 0, notDescribed=8)
    assert outcomeStatus(outcome) == 'No indexed images to compare with "a red canoe".'
    assert leftOutNotes(outcome) == [
        "8 images not compared, as not indexed yet: Index Images, on the Search Parameters "
        "tab, indexes them."]


def testDescribeItsListMaySpanPages() -> None:
    assert outcomeStatus(described(1000, 5000)).endswith(
        "the best first. Shown in pages of 500.")


def testDescribeItsHintSaysTheLastMayNotShowIt() -> None:
    assert "Maximum Results" in describeHint and "may not show it at all" in describeHint
