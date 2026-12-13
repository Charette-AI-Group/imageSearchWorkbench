"""Tests for splitting search results into pages."""

from __future__ import annotations

import pytest

from imageSearchWorkbench.services.resultPagesService import (
    clampPage,
    describePage,
    describeView,
    pageCount,
    pageNumbers,
    pageSlice,
)


@pytest.mark.parametrize("total, pages", [(0, 0), (1, 1), (500, 1), (501, 2), (2345, 5)])
def testPagesAreCountedWithALastPartPage(total, pages) -> None:
    assert pageCount(total, 500) == pages


def testAPageIsItsShareOfTheList() -> None:
    images = list(range(1, 1201))
    assert images[pageSlice(1, 500)] == list(range(1, 501))
    assert images[pageSlice(3, 500)] == list(range(1001, 1201))  # the part page at the end


def testAPageOutsideTheRangeIsBroughtInside() -> None:
    assert clampPage(0, 5) == 1 and clampPage(9, 5) == 5 and clampPage(3, 5) == 3


def testAFewPagesAllGetAButton() -> None:
    assert pageNumbers(1, 1) == [1]
    assert pageNumbers(4, 9) == list(range(1, 10))


@pytest.mark.parametrize("current, shown", [
    (1, [1, 2, 3, 4, 5, 6, 7, None, 20]),
    (5, [1, 2, 3, 4, 5, 6, 7, None, 20]),
    (6, [1, None, 4, 5, 6, 7, 8, None, 20]),
    (10, [1, None, 8, 9, 10, 11, 12, None, 20]),
    (16, [1, None, 14, 15, 16, 17, 18, 19, 20]),
    (20, [1, None, 14, 15, 16, 17, 18, 19, 20]),
])
def testManyPagesShowTheEndsAndTheNeighbourhood(current, shown) -> None:
    assert pageNumbers(current, 20) == shown


def testTheRowKeepsItsLengthWhereverYouAre() -> None:
    assert {len(pageNumbers(page, 50)) for page in range(1, 51)} == {9}


def testASingleLeftOutPageIsOfferedRatherThanAnEllipsis() -> None:
    assert pageNumbers(6, 10) == [1, None, 4, 5, 6, 7, 8, 9, 10]
    assert None not in pageNumbers(5, 10)[:6]


def testAPageIsDescribedByTheImagesItShows() -> None:
    assert describePage(1, 500, 2345) == "Images 1–500 of 2,345"
    assert describePage(5, 500, 2345) == "Images 2,001–2,345 of 2,345"
    assert describePage(3, 500, 1001) == "Image 1,001 of 1,001"  # one on the last page


def testWhatIsOnScreenIsCountedInAllTheImagesFound() -> None:
    assert describeView(601, 601, 1298) == "Currently viewing image 602 of 1,298"
    assert describeView(600, 611, 1298) == "Currently viewing images 601–612 of 1,298"
