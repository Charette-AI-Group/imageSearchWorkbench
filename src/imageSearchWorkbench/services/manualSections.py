"""Finding a section of the user manual by its heading.

A section is named the way GitHub names a heading's anchor: "File Name
Contains" is file-name-contains. So the same name opens the published
manual at that heading (its URL with #file-name-contains) and finds the
heading in the copy on this disk, which the app shows itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

headingPattern = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
fencePattern = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True)
class ManualHeading:
    level: int
    text: str  # as shown, without its markup
    section: str  # its anchor name


def plainText(markdown: str) -> str:
    """A heading's words without emphasis, code or link markup."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", markdown)  # [words](link) -> words
    return re.sub(r"[*_`]", "", text).strip()


def sectionOf(heading: str) -> str:
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = plainText(heading).lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def headingsOf(markdown: str) -> list[ManualHeading]:
    headings: list[ManualHeading] = []
    inFence = False
    for line in markdown.splitlines():
        if fencePattern.match(line):
            inFence = not inFence
            continue
        match = None if inFence else headingPattern.match(line)
        if match:
            text = plainText(match.group(2))
            headings.append(ManualHeading(len(match.group(1)), text, sectionOf(text)))
    return headings


def headingFor(markdown: str, section: str) -> ManualHeading | None:
    return next((heading for heading in headingsOf(markdown) if heading.section == section),
                None)


def sectionUrl(manualUrl: str, section: str) -> str:
    """The published manual's address, at a section."""
    base = manualUrl.split("#", 1)[0]
    return f"{base}#{section}" if section else base
