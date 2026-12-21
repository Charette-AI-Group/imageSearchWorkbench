"""Tests for CLIP's byte-pair tokenizer, on a vocabulary small enough to follow by hand.

testRealTextModel.py checks it against CLIP's own vocabulary, once downloaded.
"""

from __future__ import annotations

import json

from imageSearchWorkbench.services.imageIndex.clipTokenizer import (
    ClipTokenizer,
    bytesToCharacters,
    cleaned,
    contextLength,
)

vocabulary = {"<|startoftext|>": 0, "<|endoftext|>": 1, "c": 2, "a": 3, "t": 4,
              "t</w>": 5, "a</w>": 6, "ca": 7, "cat</w>": 8, "s</w>": 9, "!</w>": 10,
              "'s</w>": 11, "2</w>": 12, "Ã": 13, "©</w>": 14, "Ã©</w>": 15, "'": 16}
merges = [("c", "a"), ("ca", "t</w>"), ("Ã", "©</w>"), ("'", "s</w>")]


def tokenizer() -> ClipTokenizer:
    return ClipTokenizer(vocabulary, merges)


def testEveryByteHasACharacterOfItsOwn() -> None:
    characters = bytesToCharacters()
    assert len(set(characters.values())) == 256
    assert characters[ord("a")] == "a" and characters[ord("!")] == "!"
    assert characters[ord(" ")] == "\u0120"  # as GPT-2 has it: Ġ


def testTextIsCleanedAsClipCleansIt() -> None:
    assert cleaned("  A Red\tCanoe &amp; a\n Lake  ") == "a red canoe & a lake"


def testWordsAreMergedInTheOrderOfTheMerges() -> None:
    assert tokenizer().encode("cat") == [0, 8, 1]
    assert tokenizer().encode("Cat cat") == [0, 8, 8, 1]  # lower case, each word on its own


def testAWordNoMergeCoversStaysInPieces() -> None:
    assert tokenizer().encode("tca") == [0, 4, 2, 6, 1]  # t, c, a</w>: no merge joins them


def testPunctuationDigitsAndContractionsAreWordsOfTheirOwn() -> None:
    assert tokenizer().encode("cat's 2 cats!") == [0, 8, 11, 12, 7, 4, 9, 10, 1]


def testLettersOutsideAsciiGoByTheirBytes() -> None:
    assert tokenizer().encode("\u00e9") == [0, 15, 1]  # é is two bytes, merged back into one piece


def testALongDescriptionIsCutToWhatTheModelReads() -> None:
    ids = tokenizer().encode("cat " * 200)
    assert len(ids) == contextLength
    assert ids[0] == 0 and ids[-1] == 1 and set(ids[1:-1]) == {8}


def testTheFilesAreReadAsTheModelPublishesThem(tmp_path) -> None:
    (tmp_path / "vocab.json").write_text(json.dumps(vocabulary), encoding="utf-8")
    lines = ["#version: 0.2", *(" ".join(pair) for pair in merges), ""]
    (tmp_path / "merges.txt").write_text("\n".join(lines), encoding="utf-8")

    made = ClipTokenizer.fromFiles(tmp_path / "vocab.json", tmp_path / "merges.txt")

    assert made.encode("cat") == [0, 8, 1]
