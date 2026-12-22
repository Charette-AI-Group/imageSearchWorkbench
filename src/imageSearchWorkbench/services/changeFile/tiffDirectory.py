"""The directory of a TIFF file, which is also how a photo's EXIF data is laid out.

A TIFF file is a header and a directory of 12-byte entries, one per tag, sorted by
tag; everything else is found by its offset in the file. An entry holds its value
if that fits in 4 bytes, or else where it is.

Among the tags, the orientation says which way up the picture is shown. Cameras
store a picture as the sensor saw it, and say there how to turn it upright.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from imageSearchWorkbench.services.changeFile.fileChange import ChangeRefused

entrySize = 12
orientationTag = 274
shortType, longType = 3, 4
sizeOfType = {1: 1, 2: 1, shortType: 2, longType: 4}  # the types numbers are read from

# The eight orientations: 1 is as stored; 6, 3 and 8 are turned right once, twice and
# three times; 2, 7, 4 and 5 are the same four, mirrored first. (mirrored, turns right):
turnsOf = {1: (False, 0), 6: (False, 1), 3: (False, 2), 8: (False, 3),
           2: (True, 0), 7: (True, 1), 4: (True, 2), 5: (True, 3)}
orientationFor = {turns: value for value, turns in turnsOf.items()}


def turnedOnce(orientation: int, right: bool) -> int:
    """The orientation a quarter turn on from `orientation`, to the right or left."""
    mirrored, turns = turnsOf[orientation]
    return orientationFor[mirrored, (turns + (1 if right else -1)) % 4]


def damaged(kind: str) -> ChangeRefused:
    return ChangeRefused(f"It is not put together as a {kind} file should be.",
                         "Open it in a photo editor and save it again, then rotate it.")


@dataclass
class Directory:
    data: bytes  # the whole TIFF data
    order: Literal["little", "big"]
    offset: int  # where the directory starts: a count, then the entries
    entries: list[bytes]
    following: bytes  # where the next directory is, as stored; zeros if there is none

    def number(self, stored: bytes) -> int:
        return int.from_bytes(stored, self.order)

    def bytesOf(self, value: int, size: int) -> bytes:
        return value.to_bytes(size, self.order)

    def indexOf(self, tag: int) -> int | None:
        tags = [self.number(entry[:2]) for entry in self.entries]
        return tags.index(tag) if tag in tags else None

    def numbers(self, tag: int) -> list[int]:
        """The whole numbers a tag holds; none if it is not there."""
        index = self.indexOf(tag)
        if index is None:
            return []
        entry = self.entries[index]
        size = sizeOfType.get(self.number(entry[2:4]))
        if size is None:
            return []
        length = size * self.number(entry[4:8])
        start = self.number(entry[8:12])
        stored = entry[8:8 + length] if length <= 4 else self.data[start:start + length]
        if len(stored) < length:
            raise damaged("TIFF")
        return [self.number(stored[at:at + size]) for at in range(0, length, size)]

    def first(self, tag: int, otherwise: int) -> int:
        return (self.numbers(tag) or [otherwise])[0]

    def orientation(self) -> int:
        """1 to 8; 1, as stored, when the tag is missing or makes no sense."""
        value = self.first(orientationTag, 1)
        return value if value in turnsOf else 1

    def entryOf(self, tag: int, value: int, kind: int) -> bytes:
        """An entry holding one number, a short or a long."""
        return (self.bytesOf(tag, 2) + self.bytesOf(kind, 2) + self.bytesOf(1, 4)
                + self.bytesOf(value, sizeOfType[kind]).ljust(4, b"\0"))

    def placeOf(self, index: int) -> int:
        """Where the entry at `index` is in the data."""
        return self.offset + 2 + index * entrySize


def readDirectory(data: bytes, offset: int | None = None) -> Directory:
    """The directory at `offset` of the TIFF `data`, or its first."""
    order = {b"II*\0": "little", b"MM\0*": "big"}.get(data[:4])
    if order is None:
        raise damaged("TIFF")
    if offset is None:
        offset = int.from_bytes(data[4:8], order)
    start = offset + 2
    end = start + int.from_bytes(data[offset:start], order) * entrySize
    if offset < 8 or start > len(data) or end > len(data):
        raise damaged("TIFF")
    entries = [data[at:at + entrySize] for at in range(start, end, entrySize)]
    return Directory(data, order, offset, entries, data[end:end + 4].ljust(4, b"\0"))


def withOrientation(data: bytes, value: int) -> bytes:
    """The TIFF `data` with its orientation tag set.

    A tag already there is overwritten in place. Otherwise a longer copy of the
    directory goes at the end and the header points to it, so nothing else moves
    and no offset breaks.
    """
    directory = readDirectory(data)
    entry = directory.entryOf(orientationTag, value, shortType)
    index = directory.indexOf(orientationTag)
    if index is not None:
        place = directory.placeOf(index)
        return data[:place] + entry + data[place + entrySize:]
    entries = sorted([*directory.entries, entry], key=lambda each: directory.number(each[:2]))
    start = len(data) + len(data) % 2  # directories start at even offsets
    return (data[:4] + directory.bytesOf(start, 4) + data[8:].ljust(start - 8, b"\0")
            + directory.bytesOf(len(entries), 2) + b"".join(entries) + directory.following)
