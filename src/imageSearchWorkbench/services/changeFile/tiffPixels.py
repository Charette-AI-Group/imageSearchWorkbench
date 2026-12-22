"""Rotating a TIFF by turning its pixels, inside the file.

Windows shows a TIFF as its pixels are, whatever its orientation tag says, so the
pixels have to be turned. In a TIFF that is not compressed, as scanners save
them, they are plain numbers and as many turned as not: they are written back
where they were, and only the entries that describe them change. All the rest -
colour profile, date, camera details - stays where it is, to the byte.

The turned pixels are one strip, as its place and length then fit in their
entries. A small second page is the first one's thumbnail, and is turned with it.
A compressed TIFF, one with several real pages, or Photoshop layers, is refused.
"""

from __future__ import annotations

import numpy as np

from imageSearchWorkbench.services.changeFile.fileChange import ChangeRefused
from imageSearchWorkbench.services.changeFile.tiffDirectory import (
    Directory,
    damaged,
    entrySize,
    longType,
    orientationTag,
    readDirectory,
    shortType,
    turnedOnce,
    turnsOf,
)

widthTag, heightTag, bitsTag, compressionTag = 256, 257, 258, 259
stripOffsetsTag, samplesTag, rowsPerStripTag, stripLengthsTag = 273, 277, 278, 279
acrossTag, downTag = 282, 283  # dots per inch
planarTag = 284
morePicturesTag, photoshopLayersTag = 330, 37724
thumbnailShare = 4  # a page this many times smaller than the first, each way, is its thumbnail
maxPages = 1000

elsewhere = "Rotate it in a photo editor instead."


def turnedTiff(tiff: bytes, right: bool) -> bytes:
    """The TIFF file `tiff` with its picture turned a quarter turn to the right or left."""
    data = bytearray(tiff)
    for page in pagesOf(tiff):
        turnPage(data, page, right)
    return bytes(data)


def pagesOf(tiff: bytes) -> list[Directory]:
    """The first page, and any thumbnail of it; refused if there is more in the file."""
    pages = [readDirectory(tiff)]
    first = pages[0]
    if first.indexOf(morePicturesTag) is not None or first.indexOf(photoshopLayersTag) is not None:
        raise ChangeRefused("It holds more than the picture shown, such as Photoshop layers, "
                            "which would not be rotated with it.", elsewhere)
    while (offset := pages[-1].number(pages[-1].following)) and len(pages) < maxPages:
        page = readDirectory(tiff, offset)
        if any(page.first(tag, 1) * thumbnailShare > first.first(tag, 1)
               for tag in (widthTag, heightTag)):
            raise ChangeRefused("It has several pages, and only the first is shown here.",
                                elsewhere)
        pages.append(page)
    return pages


def turnPage(data: bytearray, page: Directory, right: bool) -> None:
    """Turn the pixels of `page` in `data`, the whole file, and the entries about them."""
    width, height = page.first(widthTag, 0), page.first(heightTag, 0)
    samples = page.first(samplesTag, 1)
    bits = page.numbers(bitsTag) or [1]
    if page.first(compressionTag, 1) != 1:
        raise ChangeRefused("It is a compressed TIFF, and only uncompressed ones can be "
                            "rotated here.", elsewhere)
    if (any(each % 8 for each in bits) or (samples > 1 and page.first(planarTag, 1) != 1)
            or len(bits) not in (1, samples)):
        raise ChangeRefused("Its pixels are stored in a way that cannot be rotated here.",
                            elsewhere)
    pixelSize = sum(bits if len(bits) == samples else bits * samples) // 8
    start, length = wholeStrip(page), width * height * pixelSize
    if not length or start + length > len(data) or length > sum(page.numbers(stripLengthsTag)):
        raise damaged("TIFF")

    pixels = np.frombuffer(bytes(data[start:start + length]), np.uint8)
    mirrored, turns = turnsOf[turnedOnce(page.orientation(), right)]
    pixels = pixels.reshape(height, width, pixelSize)
    turned = np.rot90(pixels[:, ::-1] if mirrored else pixels, -turns)
    data[start:start + length] = turned.tobytes()

    if turns % 2:  # what was across is now down
        swapValues(data, page, widthTag, heightTag)
        swapValues(data, page, acrossTag, downTag)
    put(data, page, stripOffsetsTag, start, longType)
    put(data, page, stripLengthsTag, length, longType)
    put(data, page, rowsPerStripTag, turned.shape[0], longType)
    put(data, page, orientationTag, 1, shortType)


def wholeStrip(page: Directory) -> int:
    """Where the pixels start; refused unless the strips follow one another."""
    starts, lengths = page.numbers(stripOffsetsTag), page.numbers(stripLengthsTag)
    if not starts or len(starts) != len(lengths):
        raise damaged("TIFF")
    if any(start + length != following
           for start, length, following in zip(starts, lengths, starts[1:])):
        raise ChangeRefused("Its pixels are stored in a way that cannot be rotated here.",
                            elsewhere)
    return starts[0]


def put(data: bytearray, page: Directory, tag: int, value: int, kind: int) -> None:
    """Set `tag`, if the page has it: one left out has a default, which still holds."""
    index = page.indexOf(tag)
    if index is not None:
        place = page.placeOf(index)
        data[place:place + entrySize] = page.entryOf(tag, value, kind)


def swapValues(data: bytearray, page: Directory, one: int, other: int) -> None:
    """Give each of two tags the other's value, wherever it is kept."""
    first, second = page.indexOf(one), page.indexOf(other)
    if first is None or second is None:
        return
    for index, source in ((first, second), (second, first)):
        place = page.placeOf(index)
        data[place + 2:place + entrySize] = page.entries[source][2:]
