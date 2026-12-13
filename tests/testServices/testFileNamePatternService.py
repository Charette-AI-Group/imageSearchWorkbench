"""Tests for matching file names against File Name Contains."""

from __future__ import annotations

import pytest

from imageSearchWorkbench.services.fileNamePatternService import (
    alternativesOf,
    describeFileNameText,
    fileNameMatches,
)


def testAFileNameMatchesWholeOrInPartWithCaseIgnored() -> None:
    assert fileNameMatches("IMG_2041.jpg", "IMG_2041.jpg")  # the whole name
    assert fileNameMatches("IMG_2041.jpg", "2041")  # part of it
    assert fileNameMatches("IMG_2041.jpg", "img_20")  # case ignored
    assert fileNameMatches("IMG_2041.jpg", " 2041 ")  # stray spaces typed around it
    assert not fileNameMatches("IMG_2041.jpg", "2042")


@pytest.mark.parametrize("text", ["", "   ", ";", " ; ; "])
def testNothingTypedMatchesAnything(text) -> None:
    assert fileNameMatches("anything.png", text)


@pytest.mark.parametrize("name", ["Louise and Francois 1998.jpg", "Louise-Francois.jpg",
                                  "LouiseFrancois.jpg", "With louise, then FRANCOIS.png"])
def testAStarStandsForAnyCharactersOrNone(name) -> None:
    assert fileNameMatches(name, "Louise*Francois")


def testAStarKeepsTheOrder() -> None:
    assert not fileNameMatches("Francois and Louise.jpg", "Louise*Francois")


@pytest.mark.parametrize("text", ["*", "**", "*2041*", "IMG**2041"])
def testStarsAtTheEndsOrInARunChangeNothing(text) -> None:
    assert fileNameMatches("IMG_2041.jpg", text)


def testAQuestionMarkStandsForExactlyOneCharacter() -> None:
    assert fileNameMatches("Gray sky.jpg", "Gr?y")
    assert fileNameMatches("Grey sky.jpg", "Gr?y")
    assert not fileNameMatches("Gry sky.jpg", "Gr?y")  # not none
    assert not fileNameMatches("Greey sky.jpg", "Gr?y")  # nor two
    assert fileNameMatches("IMG_2011.jpg", "IMG_20?1")
    assert not fileNameMatches("IMG_2041.jpg", "IMG_20?2")


def testASemicolonSeparatesAlternatives() -> None:
    assert fileNameMatches("Andy at the lake.jpg", "Andy;Andie")
    assert fileNameMatches("andie 2004.jpg", "Andy ; Andie")
    assert not fileNameMatches("Anderson.jpg", "Andy;Andie")
    assert fileNameMatches("Beach.png", "*.jpg;*.png")


@pytest.mark.parametrize("name, text", [
    ("Beach [2].jpg", "[2]"),  # brackets are not sets
    ("Beach (1).jpg", "(1)"),
    ("IMG_2041.jpg", ".jpg"),
    ("cost $5+tax.jpg", "$5+tax"),
    ("a^b|c.jpg", "a^b|c"),
])
def testOtherCharactersAreTakenAsTyped(name, text) -> None:
    assert fileNameMatches(name, text)


def testADotIsADotNotAnyCharacter() -> None:
    assert not fileNameMatches("IMG_2041xjpg.png", "2041.jpg")
    assert not fileNameMatches("Beach 2.jpg", "[2]")


def testTheAlternativesAreTrimmedAndEmptyOnesDropped() -> None:
    assert alternativesOf(" Andy ;; Andie ; ") == ["Andy", "Andie"]


@pytest.mark.parametrize("text, words", [
    ("", ""),
    (" ; ", ""),
    ("2041", 'File name contains "2041"'),
    ("Louise*Francois", 'File name contains "Louise*Francois"'),
    ("Andy; Andie", 'File name contains "Andy" or "Andie"'),
    ("a;b;c", 'File name contains "a", "b" or "c"'),
])
def testTheCriterionIsDescribedInWords(text, words) -> None:
    assert describeFileNameText(text) == words
