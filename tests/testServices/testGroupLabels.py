"""Tests for saying which group an image is in, and keeping groups whole."""

from __future__ import annotations

from pathlib import Path

from imageSearchWorkbench.services.duplicates import groupLabels as labels


def testEachImageSaysItsGroupAndCopy() -> None:
    groupOf = [1, 1, 1, 2, 2]
    assert labels.captionsFor(groupOf, range(5)) == [
        "Group 1 of 2, copy 1 of 3", "Group 1 of 2, copy 2 of 3", "Group 1 of 2, copy 3 of 3",
        "Group 2 of 2, copy 1 of 2", "Group 2 of 2, copy 2 of 2"]
    assert labels.captionsFor(groupOf, range(3, 5))[0] == "Group 2 of 2, copy 1 of 2"


def testEveryOtherGroupIsShaded() -> None:
    assert labels.shadedRows([1, 1, 2, 2, 2, 3]) == [False, False, True, True, True, False]


def testTheViewIsDescribedByGroup() -> None:
    groupOf = [1, 1, 2, 2, 3, 3]
    assert labels.describeGroupView(groupOf, 3, 3) == "Currently viewing group 2 of 3, copy 2 of 2"
    assert labels.describeGroupView(groupOf, 2, 3) == "Currently viewing group 2 of 3"
    assert labels.describeGroupView(groupOf, 1, 4) == "Currently viewing groups 1–3 of 3"


def testAnImageLeftWithNoCopyGoesAndTheGroupsAreRenumbered() -> None:
    a1, a2, b1, b2, c1, c2 = (Path(f"{name}.jpg") for name in ("a1", "a2", "b1", "b2", "c1", "c2"))
    found, groupOf = [a1, a2, b1, b2, c1, c2], [1, 1, 2, 2, 3, 3]

    kept, groups, alone = labels.keepGroups(found, groupOf, [a1, a2, b1, c1, c2])

    assert kept == [a1, a2, c1, c2]
    assert groups == [1, 1, 2, 2]
    assert alone == 1
