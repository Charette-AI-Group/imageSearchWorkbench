"""Tests for what a search found, in words."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.searchOutcomeText import (
    leftOutNotes,
    outcomeStatus,
    takenOffNote,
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
        "12 images not compared, as not described yet: Describe Images, on the Search "
        "Parameters tab, describes them.",
        "1 file not compared, as it cannot be read as pictures."]


def testCopiesLeftAloneAreSaidWithThoseTakenOff() -> None:
    assert takenOffNote(3, 0, 7) == (
        "3 were taken off with folders removed from the search folders; 7 left.")
    assert takenOffNote(1, 2, 4) == (
        "1 was taken off with folders removed from the search folders, and 2 images with "
        "no copy left in the rest were taken off too; 4 left.")
