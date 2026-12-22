"""Rotating a JPEG by its orientation tag, without touching a pixel.

Turning the pixels of a JPEG means compressing them again, which loses a little
each time. The tag says which way up the picture is shown, so setting it rotates
the picture and leaves everything else in the file alone. File Explorer, Windows
Photos, web browsers and this app all go by it.

A JPEG starts with segments: the tag is in the EXIF one, which holds a small TIFF
file (tiffDirectory.py). A picture without EXIF data is given a segment with
nothing but the tag.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from imageSearchWorkbench.services.changeFile.fileChange import ChangeRefused
from imageSearchWorkbench.services.changeFile.tiffDirectory import (
    damaged,
    readDirectory,
    turnedOnce,
    withOrientation,
)

exifName = b"Exif\0\0"
xmpName = b"http://ns.adobe.com/xap/1.0/\0"
xmpOrientation = re.compile(rb"tiff:Orientation(?:\s*=\s*[\"']|>)([1-8])(?=[\"'<])")
maxSegment = 65535 - 2  # a segment's length, in two bytes, counts itself
bareExif = b"MM\0*\0\0\0\x08\0\0\0\0\0\0"  # a header, and a directory with nothing in it

app0, app1, startOfPicture, endOfImage = 0xE0, 0xE1, 0xDA, 0xD9


@dataclass
class Segment:
    marker: int
    start: int  # of its data, past the marker and the length
    end: int


def segmentsOf(jpeg: bytes) -> Iterator[Segment]:
    """The segments before the picture itself: EXIF, XMP, colour profile, and so on."""
    at = 2
    while True:
        if jpeg[at:at + 1] != b"\xff":
            raise damaged("JPEG")
        while jpeg[at:at + 1] == b"\xff":  # any number of these may come before a marker
            at += 1
        marker = jpeg[at] if at < len(jpeg) else 0
        if marker in (startOfPicture, endOfImage):
            return
        length = int.from_bytes(jpeg[at + 1:at + 3], "big")
        if marker == 0 or length < 2 or at + 1 + length > len(jpeg):
            raise damaged("JPEG")
        yield Segment(marker, at + 3, at + 1 + length)
        at += 1 + length


def turnedJpeg(jpeg: bytes, right: bool) -> bytes:
    """The JPEG file `jpeg`, shown a quarter turn to the right or left of how it was."""
    segments = list(segmentsOf(jpeg))
    exif = next((segment for segment in segments if segment.marker == app1
                 and jpeg.startswith(exifName, segment.start)), None)
    tags = bareExif if exif is None else jpeg[exif.start + len(exifName):exif.end]
    value = turnedOnce(readDirectory(tags).orientation(), right)
    data = exifName + withOrientation(tags, value)
    if len(data) > maxSegment:
        raise ChangeRefused("Its EXIF data is full, with no room to say which way up it is.",
                            "Rotate it in a photo editor instead.")
    if exif is not None:
        start, end = exif.start - 4, exif.end  # from its marker
    else:
        start = end = endOfOpening(segments)
    segment = b"\xff\xe1" + (len(data) + 2).to_bytes(2, "big") + data
    return withXmpOrientation(jpeg[:start] + segment + jpeg[end:], value)


def endOfOpening(segments: list[Segment]) -> int:
    """Where EXIF data goes: first, but for the JFIF segments that open the file."""
    end = 2
    for segment in segments:
        if segment.marker != app0:
            break
        end = segment.end
    return end


def withXmpOrientation(jpeg: bytes, value: int) -> bytes:
    """Photo editors keep the tag a second time, as XMP text: if it is there, it must agree."""
    changed = bytearray(jpeg)
    for segment in segmentsOf(jpeg):
        if segment.marker == app1 and jpeg.startswith(xmpName, segment.start):
            for found in xmpOrientation.finditer(jpeg, segment.start, segment.end):
                changed[found.start(1)] = ord(str(value))
    return bytes(changed)
