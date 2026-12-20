"""Tests for what a search found, in words."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.searchOutcome import SearchOutcome
from imageSearchWorkbench.services.searchOutcomeText import (
    leftOutNotes,
    outcomeStatus,
    takenOffNote,
)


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
