"""Tests for whether search results stay when the search changes, and which images."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.models.searchParameters import SearchKind, SearchParameters
from imageSearchWorkbench.services.keptResultsService import (
    keepAllBut,
    keepCovered,
    nearestKept,
    stillAnswers,
)


def images(folder: Path, *names: str) -> list[Path]:
    return [folder / name for name in names]


def testImagesInAFolderStillListedStay(tmp_path) -> None:
    a = images(tmp_path / "A", "a1.jpg", "a2.jpg")
    b = images(tmp_path / "B", "b1.jpg")

    kept = keepCovered(a + b, [], [], [tmp_path / "A"], includeSubfolders=True)

    assert kept.found == a
    assert (kept.dropped, kept.alone) == (1, 0)
    assert kept.groupOf == [] and kept.alike == []


def testNoFolderLeftWithTheImagesKeepsNone(tmp_path) -> None:
    found = images(tmp_path / "A", "a1.jpg", "a2.jpg")

    kept = keepCovered(found, [], [], [tmp_path / "B"], includeSubfolders=True)

    assert kept.found == [] and kept.dropped == 2


def testEachLikenessStaysWithItsImage(tmp_path) -> None:
    a1, b1, a2 = (tmp_path / "A" / "a1.jpg", tmp_path / "B" / "b1.jpg",
                  tmp_path / "A" / "a2.jpg")

    kept = keepCovered([a1, b1, a2], [], [99, 95, 90], [tmp_path / "A"], includeSubfolders=True)

    assert kept.found == [a1, a2] and kept.alike == [99, 90]


def testADuplicateLeftWithNoCopyGoesToo(tmp_path) -> None:
    a1, b1 = tmp_path / "A" / "x.jpg", tmp_path / "B" / "x copy.jpg"
    a2, a3 = tmp_path / "A" / "y.jpg", tmp_path / "A" / "y copy.jpg"

    kept = keepCovered([a1, b1, a2, a3], [1, 1, 2, 2], [], [tmp_path / "A"],
                       includeSubfolders=True)

    assert kept.found == [a2, a3] and kept.groupOf == [1, 1]
    assert (kept.dropped, kept.alone) == (1, 1)


def testAnImageDeletedTakesItsLastCopyOffTheList() -> None:
    a, b, c, d, e = (Path(f"{name}.jpg") for name in "abcde")

    pair = keepAllBut(a, [a, b, c, d, e], [1, 1, 2, 2, 2], [])
    three = keepAllBut(d, [a, b, c, d, e], [1, 1, 2, 2, 2], [])

    assert (pair.found, pair.groupOf, pair.alone) == ([c, d, e], [1, 1, 1], 1)
    assert (three.found, three.groupOf, three.alone) == ([a, b, c, e], [1, 1, 2, 2], 0)


def testTheImageInViewIsFoundAgainOrTheNextOneStillThere() -> None:
    a, b, c, d = (Path(f"{name}.jpg") for name in "abcd")

    assert nearestKept([a, b, c, d], [a, c, d], 2) == 1  # c, now second
    assert nearestKept([a, b, c, d], [a, c, d], 1) == 1  # b went: c, which followed it
    assert nearestKept([a, b, c, d], [a, b], 3) == 1  # d went, and nothing after it: b
    assert nearestKept([a, b], [], 1) == 0


# ---------------------------------------------------------- stillAnswers --


def asked(*folders: Path, includeSubfolders: bool = True) -> SearchParameters:
    parameters = SearchParameters()
    parameters.folder.folders = list(folders)
    parameters.folder.includeSubfolders = includeSubfolders
    return parameters


def testTheSameSearchIsStillAnswered(tmp_path) -> None:
    assert stillAnswers(asked(tmp_path / "A"), asked(tmp_path / "A"))


def testPartOfTheSameFoldersIsStillAnswered(tmp_path) -> None:
    searched = asked(tmp_path / "A", tmp_path / "B")

    assert stillAnswers(searched, asked(tmp_path / "A"))  # one taken away
    assert stillAnswers(searched, asked(tmp_path / "a" / "Sub"))  # narrowed, any case
    assert stillAnswers(searched, asked())  # all taken away: clearing them says so


def testASubfolderNotSearchedIsNotAnswered(tmp_path) -> None:
    searched = asked(tmp_path / "A", includeSubfolders=False)

    assert not stillAnswers(searched, asked(tmp_path / "A" / "sub", includeSubfolders=False))


def testAFolderAddedOrReplacedIsNotAnswered(tmp_path) -> None:
    searched = asked(tmp_path / "A")

    assert not stillAnswers(searched, asked(tmp_path / "A", tmp_path / "B"))
    assert not stillAnswers(searched, asked(tmp_path / "B"))
    assert not stillAnswers(searched, asked(tmp_path))  # a parent: more than was searched


def testAnyOtherChangeIsNotAnswered(tmp_path) -> None:
    searched = asked(tmp_path / "A")
    named = asked(tmp_path / "A")
    named.fileNameText = "Andy"
    jpgOnly = asked(tmp_path / "A")
    jpgOnly.folder.extensions = ("jpg",)
    duplicates = asked(tmp_path / "A")
    duplicates.kind = SearchKind.duplicates

    assert not stillAnswers(searched, named)
    assert not stillAnswers(searched, jpgOnly)
    assert not stillAnswers(searched, duplicates)
    assert not stillAnswers(searched, asked(tmp_path / "A", includeSubfolders=False))


def testASettingNotInUseChangesNothing(tmp_path) -> None:
    searched = asked(tmp_path / "A")
    form = asked(tmp_path / "A")
    form.similarity.thresholdPercent = 70  # only Like an Image and Duplicates use it

    assert stillAnswers(searched, form)
