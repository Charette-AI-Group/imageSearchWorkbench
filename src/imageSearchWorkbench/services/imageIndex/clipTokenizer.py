"""Words to the numbers CLIP's text model reads: CLIP's own byte-pair tokenizer.

CLIP splits text the GPT-2 way, into byte-pair pieces from a fixed vocabulary
(vocab.json) built by a fixed list of merges (merges.txt), both fetched with
the model's text half. This is that tokenizer in plain Python, as in OpenAI's
simple_tokenizer.py, so the app needs no tokenizer library. Python's `re` has
no \\p{L} or \\p{N}; [^\\W\\d_] and \\d stand in for them, which differs only for
rare numerals such as ² or Ⅻ.

The text is cleaned as CLIP's is - HTML entities undone, runs of white space
made one, lower case - then framed by the start and end markers and cut to
the 77 tokens the model reads.
"""

from __future__ import annotations

import html
import json
import math
import re
import unicodedata
from pathlib import Path

contextLength = 77  # tokens the model reads, the start and end markers included
startToken = "<|startoftext|>"
endToken = "<|endoftext|>"
wordEnd = "</w>"
# Contractions, runs of letters, single digits, runs of anything else but spaces.
wordPattern = re.compile(r"'s|'t|'re|'ve|'m|'ll|'d|[^\W\d_]+|\d|(?:[^\s\w]|_)+",
                         re.IGNORECASE)


def bytesToCharacters() -> dict[int, str]:
    """Each byte as a printable character, as GPT-2's byte-pair encoding has it."""
    printable = [*range(ord("!"), ord("~") + 1), *range(ord("¡"), ord("¬") + 1),
                 *range(ord("®"), ord("ÿ") + 1)]
    characters = list(printable)
    others = 0
    for byte in range(256):
        if byte not in printable:  # the rest go past the byte range, in order
            printable.append(byte)
            characters.append(256 + others)
            others += 1
    return dict(zip(printable, map(chr, characters), strict=True))


def cleaned(text: str) -> str:
    """As CLIP cleans text: entities undone, white space made single spaces, lower case."""
    text = html.unescape(html.unescape(unicodedata.normalize("NFC", text)))
    return " ".join(text.split()).lower()


class ClipTokenizer:
    def __init__(self, vocabulary: dict[str, int], merges: list[tuple[str, str]]) -> None:
        self.vocabulary = vocabulary
        self.ranks = {pair: rank for rank, pair in enumerate(merges)}
        self.byteCharacters = bytesToCharacters()
        self.known: dict[str, list[str]] = {}

    @classmethod
    def fromFiles(cls, vocabularyPath: Path, mergesPath: Path) -> ClipTokenizer:
        vocabulary = json.loads(vocabularyPath.read_text(encoding="utf-8"))
        lines = mergesPath.read_text(encoding="utf-8").splitlines()
        merges = [(first, second) for first, second in
                  (line.split() for line in lines if line and not line.startswith("#"))]
        return cls(vocabulary, merges)

    def pieces(self, word: str) -> list[str]:
        """A word, as printable byte characters, merged into the vocabulary's pieces."""
        if word in self.known:
            return self.known[word]
        parts = [*word[:-1], word[-1] + wordEnd]
        while len(parts) > 1:
            pairs = set(zip(parts, parts[1:], strict=False))
            best = min(pairs, key=lambda pair: self.ranks.get(pair, math.inf))
            if best not in self.ranks:
                break
            merged: list[str] = []
            index = 0
            while index < len(parts):
                if index < len(parts) - 1 and (parts[index], parts[index + 1]) == best:
                    merged.append(parts[index] + parts[index + 1])
                    index += 2
                else:
                    merged.append(parts[index])
                    index += 1
            parts = merged
        self.known[word] = parts
        return parts

    def encode(self, text: str) -> list[int]:
        """The token ids of `text`, framed by the start and end markers, at most 77 in all."""
        ids: list[int] = []
        for word in wordPattern.findall(cleaned(text)):
            characters = "".join(self.byteCharacters[byte] for byte in word.encode("utf-8"))
            ids.extend(self.vocabulary[piece] for piece in self.pieces(characters))
        return [self.vocabulary[startToken], *ids[:contextLength - 2],
                self.vocabulary[endToken]]
