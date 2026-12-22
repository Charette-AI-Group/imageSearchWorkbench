"""Rotating an image's file a quarter turn, to the left or right, with nothing lost.

How depends on the kind of file. A JPEG is turned by its orientation tag, as its
pixels cannot be saved again without loss (jpegOrientation.py). The pixels of an
uncompressed TIFF are turned inside the file (tiffPixels.py). A PNG or a BMP is
read, turned and saved again, which loses nothing. Turned pixels are read back
and compared with the original's before the new file takes the old one's place.
Other kinds are not rotated: a WebP would lose quality, and Qt cannot write a GIF
or HEIC.

Which files can be is decided by the extension, as it is cheap (`canRotate`, for
the menu); how, by what the file really is, as a PNG named .jpg is common enough.
"""

from __future__ import annotations

import os
import zlib
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage, QImageReader, QImageWriter, QTransform

from imageSearchWorkbench.services.changeFile.fileChange import (
    ChangeRefused,
    changing,
    describeFailure,
    replaceContents,
)
from imageSearchWorkbench.services.changeFile.jpegOrientation import turnedJpeg
from imageSearchWorkbench.services.changeFile.tiffDirectory import (
    readDirectory,
    withOrientation,
)
from imageSearchWorkbench.services.changeFile.tiffPixels import turnedTiff

rotatedTypes = frozenset({"jpg", "jpeg", "jpe", "jfif", "tif", "tiff", "png", "bmp"})

jpegStart = b"\xff\xd8"
tiffStarts = (b"II*\0", b"MM\0*")
pngStart = b"\x89PNG\r\n\x1a\n"
pngHeaderEnd = len(pngStart) + 25  # the first chunk, IHDR, is always this long
bmpStart = b"BM"

elsewhere = "Rotate it in a photo editor instead."


def canRotate(path: Path) -> bool:
    """Whether files of this kind can be rotated without loss, by extension: no I/O."""
    return path.suffix.lower().lstrip(".") in rotatedTypes


def rotateFile(path: Path, right: bool) -> int:
    """Rotate the image file a quarter turn, right or left; returns its size now, in bytes.

    Raises ChangeRefused for a file that cannot be rotated, FileNotFoundError if
    it has gone, and OSError for anything the system refuses. Slow I/O.
    """
    with changing:
        if not path.is_file():
            raise FileNotFoundError(2, "No such file", str(path))
        if not os.access(path, os.W_OK):
            raise ChangeRefused("The file is marked read-only.",
                                "Untick Read-only in its Properties, in File Explorer, "
                                "then rotate it.")
        contents = rotated(path.read_bytes(), right)
        replaceContents(path, contents)
        return len(contents)


def rotated(contents: bytes, right: bool) -> bytes:
    """The image file `contents`, turned, as a file again."""
    if contents.startswith(jpegStart):
        return turnedJpeg(contents, right)
    if contents.startswith(tiffStarts):
        turned = turnedTiff(contents, right)
        checkTurned(turnedImage(decoded(contents, "tiff"), right), turned, "tiff")
        return turned
    if contents.startswith(pngStart):
        return savedAgain(contents, "png", right, keptChunks(contents))
    if contents.startswith(bmpStart):
        return savedAgain(contents, "bmp", right)
    raise ChangeRefused("It is not a JPEG, TIFF, PNG or BMP picture, whatever its name says.",
                        elsewhere)


# ------------------------------------------------------------------- pixels --


def decoded(contents: bytes, kind: str) -> QImage:
    data = QByteArray(contents)
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, QByteArray(kind.encode()))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ChangeRefused(f"It cannot be read as a picture: {reader.errorString()}.",
                            "Open it in a photo editor and save it again, then rotate it.")
    return image


def turnedImage(image: QImage, right: bool) -> QImage:
    turned = image.transformed(QTransform().rotate(90 if right else -90))
    # The dots per inch across are now those down.
    turned.setDotsPerMeterX(image.dotsPerMeterY())
    turned.setDotsPerMeterY(image.dotsPerMeterX())
    return turned


def savedAgain(contents: bytes, kind: str, right: bool, kept: bytes = b"") -> bytes:
    """A PNG or BMP with its pixels turned; `kept` goes after a PNG's header."""
    turned = turnedImage(decoded(contents, kind), right)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QImageWriter(buffer, QByteArray(kind.encode()))
    if not writer.write(turned):
        raise ChangeRefused(f"The rotated picture could not be saved: {writer.errorString()}.",
                            elsewhere)
    buffer.close()
    saved = data.data()
    if kept:
        saved = saved[:pngHeaderEnd] + kept + saved[pngHeaderEnd:]
    checkTurned(turned, saved, kind)
    return saved


def checkTurned(expected: QImage, contents: bytes, kind: str) -> None:
    """Refuse to replace a file with one that does not show exactly the same, turned."""
    if decoded(contents, kind).convertToFormat(expected.format()) != expected:
        raise ChangeRefused("The rotated picture did not come out the same as the original, "
                            "so the file was left as it is.", elsewhere)


# ---------------------------------------------------------------- PNG chunks --


def keptChunks(png: bytes) -> bytes:
    """What Qt would leave out of a PNG it saves again, to put back: its EXIF data, saying
    that the pixels are upright, as they now are."""
    kept = b""
    at = len(pngStart)
    while at + 12 <= len(png):
        end = at + 12 + int.from_bytes(png[at:at + 4], "big")  # length, name, data, checksum
        name = png[at + 4:at + 8]
        if name == b"acTL":
            raise ChangeRefused("It is an animated picture, and only its first frame would "
                                "be kept.", "Rotate it in an animation editor instead.")
        if name == b"eXIf":
            kept += uprightExif(png[at + 8:end - 4])
        at = end
    return kept


def uprightExif(exif: bytes) -> bytes:
    """A PNG's EXIF chunk holding `exif`, with the orientation some viewers would apply reset."""
    try:
        if readDirectory(exif).orientation() != 1:
            exif = withOrientation(exif, 1)
    except ChangeRefused:
        pass  # not EXIF data after all: kept as it is
    body = b"eXIf" + exif
    return len(exif).to_bytes(4, "big") + body + zlib.crc32(body).to_bytes(4, "big")


def describeRotateError(error: Exception, path: Path) -> str:
    return describeFailure(f"{path.name} could not be rotated.", path, error,
                           "rotate the image in a photo editor")
