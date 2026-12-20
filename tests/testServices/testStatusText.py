"""Tests for joining status messages that arrive together."""

from __future__ import annotations

from imageSearchWorkbench.services.statusText import joinStatus


def testTwoMessagesBecomeOneSentenceSplitBySemicolon() -> None:
    assert joinStatus("Search parameters reset to their defaults.",
                      "Add at least one search folder.") == (
        "Search parameters reset to their defaults; add at least one search folder.")


def testAnAbbreviationKeepsItsCapitals() -> None:
    assert joinStatus("Model ready.", "AI descriptions are kept.") == (
        "Model ready; AI descriptions are kept.")


def testOneMessageOrEmptyOnesStayAsTheyAre() -> None:
    assert joinStatus("Searching...") == "Searching..."
    assert joinStatus("Found 3 images.", "", "  ") == "Found 3 images."
    assert joinStatus() == ""
