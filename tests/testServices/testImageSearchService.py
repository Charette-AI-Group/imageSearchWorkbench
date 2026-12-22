"""Tests for finding the image files that match a search."""

from __future__ import annotations

import datetime
import os
from pathlib import Path

from searchFixtures import withFolder

from imageSearchWorkbench.models.searchParameters import DateSource, SearchKind
from imageSearchWorkbench.services import imageSearchService as search


def touch(path, modified: datetime.date | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    if modified is not None:
        stamp = datetime.datetime.combine(modified, datetime.time(12)).timestamp()
        os.utime(path, (stamp, stamp))
    return path


def testOnlyTheListedFileTypesAreFoundCaseIgnored(tmp_path) -> None:
    jpg = touch(tmp_path / "a.JPG")
    png = touch(tmp_path / "b.png")
    touch(tmp_path / "notes.txt")

    assert search.findImages(withFolder(tmp_path)).images == [jpg, png]


def testSubfoldersAreSearchedOnlyWhenAsked(tmp_path) -> None:
    top = touch(tmp_path / "top.jpg")
    deep = touch(tmp_path / "sub" / "deep.jpg")
    parameters = withFolder(tmp_path)

    assert search.findImages(parameters).images == [top, deep]

    parameters.folder.includeSubfolders = False
    assert search.findImages(parameters).images == [top]


def testAFoldersImagesStayTogether(tmp_path) -> None:
    """Depth first: a subfolder's images come before the next sibling folder's."""
    a1 = touch(tmp_path / "a" / "1.jpg")
    a2 = touch(tmp_path / "a" / "inner" / "2.jpg")
    b3 = touch(tmp_path / "b" / "3.jpg")

    assert search.findImages(withFolder(tmp_path)).images == [a1, a2, b3]


def testOverlappingFoldersListAnImageOnce(tmp_path) -> None:
    deep = touch(tmp_path / "sub" / "deep.jpg")
    parameters = withFolder(tmp_path)
    parameters.folder.folders.append(tmp_path / "sub")

    outcome = search.findImages(parameters)
    assert outcome.images == [deep] and outcome.matchedCount == 1


def testFileNameContainsAppliesWhateverElseIsAsked(tmp_path) -> None:
    """It is no longer one field of a section that had to be ticked."""
    wanted = touch(tmp_path / "IMG_2041.jpg")
    touch(tmp_path / "IMG_3000.jpg")
    parameters = withFolder(tmp_path)
    assert len(search.findImages(parameters).images) == 2  # empty: any name

    parameters.fileNameText = "2041"
    assert search.findImages(parameters).images == [wanted]


def testFileNameContainsTakesWildcardsAndAlternatives(tmp_path) -> None:
    andy = touch(tmp_path / "Andy at the lake.jpg")
    andie = touch(tmp_path / "andie 2004.jpg")
    both = touch(tmp_path / "Louise and Francois.jpg")
    touch(tmp_path / "Francois and Louise.jpg")
    parameters = withFolder(tmp_path)

    parameters.fileNameText = "Andy;Andie"
    assert search.findImages(parameters).images == [andie, andy]  # in name order
    parameters.fileNameText = "Louise*Francois"
    assert search.findImages(parameters).images == [both]


def testTheModifiedDateRangeIsInclusive(tmp_path) -> None:
    first = touch(tmp_path / "first.jpg", datetime.date(2026, 3, 1))
    last = touch(tmp_path / "last.jpg", datetime.date(2026, 3, 31))
    touch(tmp_path / "after.jpg", datetime.date(2026, 4, 1))
    parameters = withFolder(tmp_path)
    filters = parameters.filters
    filters.filterByDate = True
    filters.dateSource = DateSource.fileModified
    filters.fromDate, filters.toDate = datetime.date(2026, 3, 1), datetime.date(2026, 3, 31)

    assert search.findImages(parameters).images == [first, last]


def testCriteriaThatCannotBeAppliedYetAreListed(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    assert search.findImages(parameters).notApplied == []

    parameters.filters.filterByDate = True
    parameters.filters.cameraMake = "Canon"
    parameters.kind = SearchKind.description  # applied now: not listed

    assert search.findImages(parameters).notApplied == ["Date Taken (EXIF)", "Camera Make"]


def testOnlyKindsStillBeingDevelopedAreListedAsNotAppliedYet(tmp_path) -> None:
    parameters = withFolder(tmp_path)
    for kind in SearchKind:
        parameters.kind = kind
        expected = [search.kindLabels[kind]] if kind in search.kindsNotAppliedYet else []
        assert search.findImages(parameters).notApplied == expected
    assert SearchKind.duplicates not in search.kindsNotAppliedYet


def testTheListIsCutAtTheLimitButEveryMatchIsCounted(tmp_path) -> None:
    for number in range(5):
        touch(tmp_path / f"{number}.jpg")

    outcome = search.findImages(withFolder(tmp_path), limit=3)

    assert len(outcome.images) == 3 and outcome.matchedCount == 5 and outcome.truncated


def testAnUnreadableFolderIsNotedNotFatal(tmp_path) -> None:
    image = touch(tmp_path / "ok.jpg")
    parameters = withFolder(tmp_path)
    parameters.folder.folders.append(tmp_path / "gone")

    outcome = search.findImages(parameters)

    assert outcome.images == [image]
    assert outcome.unreadableFolders == [tmp_path / "gone"]


def testAStopRequestEndsTheSearch(tmp_path) -> None:
    touch(tmp_path / "a.jpg")
    outcome = search.findImages(withFolder(tmp_path), shouldStop=lambda: True)
    assert outcome.stopped and outcome.images == []


# -------------------------------------------- images still in folders --


def testAnImageIsInItsOwnFolderWithCaseAndSeparatorsIgnored(tmp_path) -> None:
    image = tmp_path / "Holidays" / "a.jpg"
    assert search.isInFolder(image, tmp_path / "Holidays", includeSubfolders=False)
    assert search.isInFolder(image, Path(str(tmp_path / "HOLIDAYS").replace("\\", "/")), False)


def testAnImageBelowAFolderIsInItOnlyWithSubfolders(tmp_path) -> None:
    image = tmp_path / "Holidays" / "Beach" / "a.jpg"
    assert search.isInFolder(image, tmp_path / "Holidays", includeSubfolders=True)
    assert not search.isInFolder(image, tmp_path / "Holidays", includeSubfolders=False)


def testAFolderWithTheSameStartIsNotAParent(tmp_path) -> None:
    """Holidays 2004 is not inside Holidays."""
    image = tmp_path / "Holidays 2004" / "a.jpg"
    assert not search.isInFolder(image, tmp_path / "Holidays", includeSubfolders=True)


def testADriveRootHoldsEverythingOnIt() -> None:
    assert search.isInFolder(Path("D:/Pictures/a.jpg"), Path("D:/"), includeSubfolders=True)


def testImagesStillInTheFoldersLeftKeepTheirOrder(tmp_path) -> None:
    a, b, c = (tmp_path / "A" / "1.jpg", tmp_path / "B" / "2.jpg", tmp_path / "A" / "x" / "3.jpg")

    assert search.imagesStillIn([a, b, c], [tmp_path / "A"], includeSubfolders=True) == [a, c]
    assert search.imagesStillIn([a, b, c], [tmp_path / "A"], includeSubfolders=False) == [a]
    assert search.imagesStillIn([a, b, c], [], includeSubfolders=True) == []


def testEachImagesSizeIsReadAndOneGoneIsLeftOut(tmp_path) -> None:
    small, large = tmp_path / "small.jpg", tmp_path / "large.jpg"
    small.write_bytes(b"x" * 10)
    large.write_bytes(b"x" * 5000)

    sizes = search.fileSizes([small, tmp_path / "gone.jpg", large])

    assert sizes == {small: 10, large: 5000}


def testReadingSizesStopsWhenAsked(tmp_path) -> None:
    images = [tmp_path / f"{number}.jpg" for number in range(3)]
    for image in images:
        image.write_bytes(b"x")
    asked = iter([False, True])

    assert search.fileSizes(images, lambda: next(asked)) == {images[0]: 1}
