"""Tests for grouping copies: how alike, colour, and no chains of copies of copies."""

from __future__ import annotations

import numpy as np
import pytest

from imageSearchWorkbench.services.duplicates import duplicateGroups as groups


def hashes(*shapes: int, colour: int = 0x808080) -> tuple[np.ndarray, np.ndarray]:
    return (np.array(shapes, dtype=np.uint64),
            np.full(len(shapes), colour, dtype=np.int64))


def byHash(shapes: np.ndarray, colours: np.ndarray, percent: int) -> list[list[int]]:
    return groups.groupsOf(len(shapes), groups.hashPairs(shapes, colours, percent))


def testHowManyBitsMayDifferAtEachSetting() -> None:
    assert [groups.maxHashDistance(percent) for percent in (100, 95, 90, 50)] == [0, 3, 6, 32]


def testByAiNinetyPercentIsACopyAndFiftyTheSameScene() -> None:
    assert groups.minCosine(100) == pytest.approx(1.0)
    assert groups.minCosine(90) == pytest.approx(0.98)
    assert groups.minCosine(50) == pytest.approx(0.90)


def testCopiesWithinTheSettingAreGroupedInOrder() -> None:
    first, second, third = 0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0, 0x00FF00FF00FF00FF
    shapes, colours = hashes(first, second, first ^ 0b1, second ^ 0b110, third)
    assert byHash(shapes, colours, 95) == [[0, 2], [1, 3]]
    assert byHash(shapes, colours, 100) == []


def testEachGroupIsCopiesOfItsFirstImageNotAChain() -> None:
    """Among numbered cards 1234 is nearly 1235, and 1235 nearly 1236: not one group."""
    shapes, colours = hashes(0b0, 0b111, 0b111111)  # 3 bits apart, then 3 more
    assert byHash(shapes, colours, 95) == [[0, 1]]


def testColoursMustBeCloseToo() -> None:
    shapes = np.array([5, 5, 5], dtype=np.uint64)
    colours = np.array([0x204060, 0xC04060, 0x214262], dtype=np.int64)  # red far, then near
    assert byHash(shapes, colours, 100) == [[0, 2]]


def testUnitVectorsAtLeastThisAlikeAreGrouped() -> None:
    base = np.array([1.0, 0.0, 0.0])
    nearly = np.array([0.99, np.sqrt(1 - 0.99**2), 0.0])  # cosine 0.99
    other = np.array([0.0, 0.0, 1.0])
    vectors = np.stack([base, other, nearly]).astype(np.float32)
    assert groups.groupsOf(3, groups.vectorPairs(vectors, 90)) == [[0, 2]]  # 0.98 and up
    assert groups.groupsOf(3, groups.vectorPairs(vectors, 100)) == []


def testNothingToCompareGivesNoGroups() -> None:
    shapes, colours = hashes()
    assert byHash(shapes, colours, 90) == []
    assert groups.groupsOf(0, groups.vectorPairs(np.zeros((0, 4), np.float32), 90)) == []


def testStoppingGivesNone() -> None:
    shapes, colours = hashes(1, 2, 3)
    assert groups.hashPairs(shapes, colours, 90, shouldStop=lambda: True) is None
    assert groups.vectorPairs(np.eye(3, dtype=np.float32), 90, lambda: True) is None


def testSmallBlocksGiveTheSameGroups(monkeypatch) -> None:
    pick = np.random.default_rng(7)
    shapes = pick.integers(0, 2**63, 300, dtype=np.uint64)
    shapes[200:240] = shapes[:40] ^ np.uint64(0b1)  # 40 copies, a bit apart
    colours = pick.integers(0, 0xFFFFFF, 300, dtype=np.int64)
    colours[200:240] = colours[:40]
    whole = byHash(shapes, colours, 95)
    monkeypatch.setattr(groups, "blockCells", 1000)  # a few rows at a time
    assert byHash(shapes, colours, 95) == whole
    assert len(whole) == 40 and all(len(group) == 2 for group in whole)


def testHowAlikeOnePictureIsByHashAgreesWithTheGrouping() -> None:
    shapes, colours = hashes(0, 0b111111, 0b1111111, (1 << 64) - 1)
    assert groups.alikeByHash(0, 0x808080, shapes, colours).tolist() == [100, 90, 89, 0]
    for percent in range(50, 101):  # at least p % alike is within the bits p allows
        for bits in range(65):
            shape = np.array([(1 << bits) - 1], dtype=np.uint64)
            alike = groups.alikeByHash(0, 0x808080, shape, np.array([0x808080]))[0]
            assert (alike >= percent) == (bits <= groups.maxHashDistance(percent))


def testAPictureInOtherColoursIsNotAlikeByHash() -> None:
    assert groups.alikeByHash(0, 0x808080, *hashes(0, colour=0x10A0FF)).tolist() == [-1]


def testHowAlikeByVectorFollowsTheCosineScale() -> None:
    cosines = [1.0, 0.9999, 0.99, 0.98, 0.9, 0.0]
    vectors = np.array([[cosine, np.sqrt(1 - cosine**2)] for cosine in cosines])
    assert groups.alikeByVector(np.array([1.0, 0.0]), vectors).tolist() == [
        100, 100, 95, 90, 50, 0]
