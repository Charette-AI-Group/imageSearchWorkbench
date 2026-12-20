"""Matching file names against what is typed in File Name Contains.

The text may be found anywhere in the name, extension included, with upper and
lower case the same. Two wildcards work as they do in File Explorer and the
Windows command prompt:

* `*` stands for any run of characters, or none: `Louise*Francois`.
* `?` stands for exactly one character: `Gr?y` finds Gray and Grey.

A `;` separates alternatives, as in a Windows file filter such as
`*.jpg;*.png`: `Andy;Andie` keeps names that contain either one.

Everything else is taken as typed. Brackets in particular are not sets, as in
some other wildcard schemes, since names such as `Beach [2].jpg` are common;
that is why this does not use `fnmatch`.
"""

from __future__ import annotations

import functools
import re

alternativeSeparator = ";"
anyRun = "*"
anyOne = "?"


def alternativesOf(text: str) -> list[str]:
    """The alternatives typed, each without the spaces around it; empty ones dropped."""
    return [part.strip() for part in text.split(alternativeSeparator) if part.strip()]


@functools.lru_cache(maxsize=128)
def patternFor(alternative: str) -> re.Pattern[str]:
    """A regular expression finding `alternative`, wildcards and all, in a casefolded name."""
    parts: list[str] = []
    for character in alternative.casefold():
        if character == anyRun:
            if parts[-1:] != [".*"]:  # a run of stars means no more than one
                parts.append(".*")
        elif character == anyOne:
            parts.append(".")
        else:
            parts.append(re.escape(character))
    # Found anywhere in the name, so stars at either end change nothing.
    while parts[:1] == [".*"]:
        parts.pop(0)
    while parts[-1:] == [".*"]:
        parts.pop()
    return re.compile("".join(parts), re.DOTALL)


def fileNameMatches(fileName: str, text: str) -> bool:
    """Whether `fileName` has any alternative in `text`; empty `text` matches anything.

    A whole name ("IMG_2041.jpg"), a part of one ("2041", "img_"), a pattern
    ("IMG_20?1", "Louise*Francois") and alternatives ("Andy;Andie") all work.
    """
    alternatives = alternativesOf(text)
    if not alternatives:
        return True
    name = fileName.casefold()
    return any(patternFor(alternative).search(name) for alternative in alternatives)


def quotedAlternatives(text: str) -> str:
    """The alternatives typed, quoted: '"Andy", "Andie" or "Andrew"'; empty for none."""
    quoted = [f'"{alternative}"' for alternative in alternativesOf(text)]
    if len(quoted) > 1:
        return f"{', '.join(quoted[:-1])} or {quoted[-1]}"
    return quoted[0] if quoted else ""


def describeFileNameText(text: str) -> str:
    """The criterion in words, for the results: File name contains "Andy" or "Andie"."""
    quoted = quotedAlternatives(text)
    return f"File name contains {quoted}" if quoted else ""
