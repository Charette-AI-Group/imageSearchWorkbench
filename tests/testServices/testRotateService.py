"""Tests for rotating image files: right way round, and with nothing lost."""

from __future__ import annotations

import os
import struct
import sys
import zlib
from pathlib import Path

import pytest
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QColor, QImage, QImageReader, QImageWriter
from searchFixtures import makePicture

from imageSearchWorkbench.services.changeFile import jpegOrientation, rotateService
from imageSearchWorkbench.services.changeFile.fileChange import ChangeRefused
from imageSearchWorkbench.services.changeFile.rotateService import (
    canRotate,
    describeRotateError,
    rotated,
    rotateFile,
)
from imageSearchWorkbench.services.changeFile.tiffDirectory import readDirectory, withOrientation

red, green, blue, white = (QColor(name) for name in ("#ff0000", "#00ff00", "#0000ff", "#ffffff"))


def quarters(path: Path, size: tuple[int, int] = (64, 32)) -> Path:
    """A picture red at the top left, green at the top right, blue and white below."""
    width, height = size
    image = QImage(width, height, QImage.Format.Format_RGB32)
    for y in range(height):
        for x in range(width):
            image.setPixelColor(x, y, ((red, green), (blue, white))[2 * y // height][
                2 * x // width])
    image.setDotsPerMeterX(4000)
    image.setDotsPerMeterY(2000)
    writer = QImageWriter(str(path))
    writer.setQuality(100)
    writer.setCompression(0 if path.suffix.startswith(".tif") else writer.compression())
    assert writer.write(image), path
    return path


def corners(path: Path) -> list[str]:
    """The colours at the top left, top right, bottom left and bottom right, as shown."""
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)
    image = reader.read()
    names = {"red": red, "green": green, "blue": blue, "white": white}

    def nearest(x: int, y: int) -> str:
        seen = image.pixelColor(x, y)
        return min(names, key=lambda name: sum(
            abs(a - b) for a, b in zip(seen.getRgb(), names[name].getRgb())))

    right, bottom = image.width() - 4, image.height() - 4
    return [nearest(3, 3), nearest(right, 3), nearest(3, bottom), nearest(right, bottom)]


upright = ["red", "green", "blue", "white"]
turnedRight = ["blue", "red", "white", "green"]
turnedLeft = ["green", "white", "red", "blue"]
kinds = ["jpg", "png", "bmp", "tif"]


@pytest.mark.parametrize("kind", kinds)
def testEachKindIsTurnedTheWayAsked(tmp_path, kind) -> None:
    path = quarters(tmp_path / f"a.{kind}")
    assert corners(path) == upright

    assert rotateFile(path, right=True) == path.stat().st_size
    assert corners(path) == turnedRight

    rotateFile(path, right=False)
    assert corners(path) == upright

    rotateFile(path, right=False)
    assert corners(path) == turnedLeft
    assert [each.name for each in tmp_path.iterdir()] == [path.name]  # nothing left beside it


@pytest.mark.parametrize("kind", ["png", "bmp", "tif"])
def testFourTurnsGiveTheSamePixelsAndDotsPerInch(tmp_path, kind) -> None:
    path = makePicture(tmp_path / f"a.{kind}", seed=3, size=(121, 80))
    rewriteUncompressed(path)
    before = QImage(str(path))

    rotateFile(path, right=True)
    turned = QImage(str(path))
    assert (turned.width(), turned.height()) == (80, 121)
    assert turned.dotsPerMeterX() == before.dotsPerMeterY()
    for _turn in range(3):
        rotateFile(path, right=True)

    after = QImage(str(path))
    assert after == before
    assert after.dotsPerMeterX() == before.dotsPerMeterX()


def rewriteUncompressed(path: Path) -> None:
    image = QImage(str(path))
    image.setDotsPerMeterX(4000)
    image.setDotsPerMeterY(2000)
    writer = QImageWriter(str(path))
    writer.setCompression(0 if path.suffix == ".tif" else writer.compression())
    assert writer.write(image)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows keeps when a file was created")
def testTheFileKeepsWhenItWasCreatedButNotWhenItWasChanged(tmp_path) -> None:
    path = quarters(tmp_path / "a.jpg")
    created = path.stat().st_birthtime
    os.utime(path, (1_000_000_000, 1_000_000_000))

    rotateFile(path, right=True)

    assert path.stat().st_birthtime == created
    assert path.stat().st_mtime > 1_000_000_000  # so the app reads the image again


# --------------------------------------------------------------------- JPEG --


def segment(marker: int, data: bytes) -> bytes:
    return bytes([0xFF, marker]) + (len(data) + 2).to_bytes(2, "big") + data


def withSegments(jpeg: bytes, *segments: bytes) -> bytes:
    """`jpeg` with segments added after the JFIF one it opens with."""
    at = jpegOrientation.endOfOpening(list(jpegOrientation.segmentsOf(jpeg)))
    return jpeg[:at] + b"".join(segments) + jpeg[at:]


def exifWith(orientation: int | None, order: str = "<") -> bytes:
    """EXIF data with a camera maker, a date in a directory of its own, and an orientation."""
    maker, taken = b"Canon\0", b"1998:07:14 10:20:30\0"
    tags = 2 if orientation is None else 3
    after = 8 + 2 + 12 * tags + 4
    entries = struct.pack(order + "HHII", 0x010F, 2, len(maker), after)
    if orientation is not None:
        entries += struct.pack(order + "HHIHH", 0x0112, 3, 1, orientation, 0)
    entries += struct.pack(order + "HHII", 0x8769, 4, 1, after + len(maker))
    dated = after + len(maker) + 2 + 12 + 4
    own = (struct.pack(order + "H", 1) + struct.pack(order + "HHII", 0x9003, 2, len(taken), dated)
           + struct.pack(order + "I", 0) + taken)
    return ((b"II*\0" if order == "<" else b"MM\0*") + struct.pack(order + "I", 8)
            + struct.pack(order + "H", tags) + entries + struct.pack(order + "I", 0)
            + maker + own)


def pictureData(jpeg: bytes) -> bytes:
    return jpeg[list(jpegOrientation.segmentsOf(jpeg))[-1].end:]


def testAJpegsPictureIsNotCompressedAgain(tmp_path) -> None:
    before = quarters(tmp_path / "a.jpg").read_bytes()
    assert pictureData(rotated(before, right=True)) == pictureData(before)


@pytest.mark.parametrize("order", ["<", ">"])
@pytest.mark.parametrize("orientation", [None, *range(1, 9)])
def testAPhotoTurnsFromHoweverItWasShownAndKeepsItsDate(tmp_path, orientation, order) -> None:
    path = quarters(tmp_path / "a.jpg")
    path.write_bytes(withSegments(path.read_bytes(), segment(
        0xE1, b"Exif\0\0" + exifWith(orientation, order))))
    topLeft, topRight, bottomLeft, bottomRight = corners(path)  # as the camera's tag has it

    rotateFile(path, right=True)

    assert corners(path) == [bottomLeft, topLeft, bottomRight, topRight]
    found = next(each for each in jpegOrientation.segmentsOf(path.read_bytes())
                 if each.marker == 0xE1)
    exif = readDirectory(path.read_bytes()[found.start + 6:found.end])
    taken = readDirectory(exif.data, exif.first(0x8769, 0))
    place = taken.number(taken.entries[0][8:12])
    assert exif.data[place:place + 19] == b"1998:07:14 10:20:30"
    assert exif.data.count(b"Canon") == 1


def testAMeaninglessOrientationCountsAsNone(tmp_path) -> None:
    path = quarters(tmp_path / "a.jpg")
    path.write_bytes(withSegments(path.read_bytes(),
                                  segment(0xE1, b"Exif\0\0" + exifWith(0))))
    rotateFile(path, right=True)
    assert corners(path) == turnedRight


def testAPhotoEditorsOwnCopyOfTheTagAgrees(tmp_path) -> None:
    xmp = b'<x tiff:Orientation="1" xmp:Rating="1"/><tiff:Orientation>1</tiff:Orientation>'
    jpeg = withSegments(quarters(tmp_path / "a.jpg").read_bytes(),
                        segment(0xE1, b"http://ns.adobe.com/xap/1.0/\0" + xmp))
    assert (b'<x tiff:Orientation="6" xmp:Rating="1"/><tiff:Orientation>6</tiff:Orientation>'
            in rotated(jpeg, right=True))


def testFullExifDataIsRefused(tmp_path) -> None:
    exif = b"Exif\0\0" + exifWith(None)
    jpeg = withSegments(quarters(tmp_path / "a.jpg").read_bytes(),
                        segment(0xE1, exif.ljust(jpegOrientation.maxSegment, b"\0")))
    with pytest.raises(ChangeRefused, match="EXIF data is full"):
        rotated(jpeg, right=True)


# --------------------------------------------------------------------- TIFF --


def makeTiff(pages: list[dict], order: str = "<", compression: int = 1,
             extra: bytes = b"PROFILE\0") -> bytes:
    """An RGB TIFF laid out as scanners do: pixels in strips, then what describes them."""
    data = (b"II*\0" if order == "<" else b"MM\0*") + b"\0\0\0\0"
    pointer = 4
    for page in pages:
        width, height, rows = page["width"], page["height"], page["rows"]
        pixels = bytes((x * 7 + y * 13 + c * 50) % 256
                       for y in range(height) for x in range(width) for c in range(3))
        strips = [pixels[at:at + rows * width * 3] for at in range(0, len(pixels),
                                                                  rows * width * 3)]
        starts = [len(data) + sum(map(len, strips[:index])) for index in range(len(strips))]
        data += pixels
        places = {}
        for name, stored in (("starts", struct.pack(f"{order}{len(starts)}I", *starts)),
                             ("lengths", struct.pack(f"{order}{len(starts)}I",
                                                     *map(len, strips))),
                             ("bits", struct.pack(order + "3H", 8, 8, 8)),
                             ("x", struct.pack(order + "2I", 300, 1)),
                             ("y", struct.pack(order + "2I", 600, 1)), ("extra", extra)):
            places[name] = len(data)
            data += stored + b"\0" * (len(stored) % 2)
        many = len(starts) > 1

        def short(tag: int, value: int) -> bytes:
            return struct.pack(order + "HHIHH", tag, 3, 1, value, 0)

        def long(tag: int, count: int, value: int, kind: int = 4) -> bytes:
            return struct.pack(order + "HHII", tag, kind, count, value)

        entries = [short(256, width), short(257, height), long(258, 3, places["bits"], 3),
                   short(259, compression), short(262, 2),
                   long(273, len(starts), places["starts"] if many else starts[0]),
                   short(277, 3), short(278, rows),
                   long(279, len(starts), places["lengths"] if many else len(pixels)),
                   long(282, 1, places["x"], 5), long(283, 1, places["y"], 5),
                   short(296, 2), long(305, len(extra), places["extra"], 7)]
        data = data[:pointer] + struct.pack(order + "I", len(data)) + data[pointer + 4:]
        data += struct.pack(order + "H", len(entries)) + b"".join(entries)
        pointer = len(data)
        data += b"\0\0\0\0"
    return data


scan = {"width": 45, "height": 30, "rows": 7}


@pytest.mark.parametrize("order", ["<", ">"])
def testAScanInStripsIsTurnedInsideItsFile(tmp_path, order) -> None:
    before = makeTiff([scan], order)
    path = tmp_path / "scan.tif"
    path.write_bytes(before)
    original = QImage(str(path))

    rotateFile(path, right=True)

    after = path.read_bytes()
    turned = QImage(str(path))
    assert len(after) == len(before)
    assert turned == rotateService.turnedImage(original, right=True)
    page = readDirectory(after)
    assert (page.first(256, 0), page.first(257, 0)) == (30, 45)
    assert after.index(b"PROFILE") == before.index(b"PROFILE")  # nothing else moved
    rotateFile(path, right=False)
    assert QImage(str(path)) == original


def testAScansThumbnailIsTurnedWithIt() -> None:
    small = {"width": 9, "height": 6, "rows": 6}

    after = rotated(makeTiff([scan, small]), right=True)

    second = readDirectory(after, int.from_bytes(readDirectory(after).following, "little"))
    assert (second.first(256, 0), second.first(257, 0)) == (6, 9)


def testAnOrientedScanIsTurnedFromHowTheAppShowsIt(tmp_path) -> None:
    path = tmp_path / "scan.tif"
    path.write_bytes(withOrientation(makeTiff([scan]), 5))  # mirrored, and turned
    shown = rotateService.decoded(path.read_bytes(), "tiff")

    rotateFile(path, right=True)

    assert QImage(str(path)) == rotateService.turnedImage(shown, right=True)
    assert readDirectory(path.read_bytes()).orientation() == 1


@pytest.mark.parametrize("tiff, reason", [
    (makeTiff([scan, scan]), "several pages"),
    (makeTiff([scan], compression=5), "compressed TIFF"),
    (makeTiff([scan])[:400], "not put together as a TIFF"),
])
def testATiffThatWouldLoseSomethingIsRefused(tiff, reason) -> None:
    with pytest.raises(ChangeRefused, match=reason):
        rotated(tiff, right=True)


# ---------------------------------------------------------------------- PNG --


def pngChunk(name: bytes, data: bytes) -> bytes:
    return len(data).to_bytes(4, "big") + name + data + zlib.crc32(name + data).to_bytes(4, "big")


def withChunk(png: bytes, name: bytes, data: bytes) -> bytes:
    at = rotateService.pngHeaderEnd
    return png[:at] + pngChunk(name, data) + png[at:]


def testAPngKeepsItsExifAndIsNotTurnedTwiceByOtherViewers(tmp_path) -> None:
    png = withChunk(quarters(tmp_path / "a.png").read_bytes(), b"eXIf", exifWith(6))

    after = rotated(png, right=True)

    at = after.index(b"eXIf")
    exif = after[at + 4:at + 4 + int.from_bytes(after[at - 4:at], "big")]
    assert readDirectory(exif).orientation() == 1
    assert b"1998:07:14" in exif
    assert pngChunk(b"eXIf", exif) in after  # with a checksum that holds


def testAnAnimatedPngIsRefused(tmp_path) -> None:
    png = withChunk(quarters(tmp_path / "a.png").read_bytes(), b"acTL", b"\0\0\0\2\0\0\0\0")
    with pytest.raises(ChangeRefused, match="animated"):
        rotated(png, right=True)


def testSeeThroughPixelsStayAsTheyWere(tmp_path) -> None:
    image = QImage(6, 4, QImage.Format.Format_ARGB32)
    image.fill(QColor(10, 20, 30, 0))
    image.setPixelColor(0, 0, QColor(200, 100, 50, 128))
    path = tmp_path / "a.png"
    assert image.save(str(path))

    rotateFile(path, right=True)

    turned = QImage(str(path))
    assert turned.pixelColor(3, 0).getRgb() == (200, 100, 50, 128)
    assert turned.pixelColor(0, 0).getRgb() == (10, 20, 30, 0)


# ----------------------------------------------------------------- refusals --


def testOnlyKindsThatLoseNothingAreOffered() -> None:
    assert all(canRotate(Path(f"a.{kind}")) for kind in ("jpg", "JPEG", "tif", "tiff", "png",
                                                         "bmp"))
    assert not any(canRotate(Path(f"a.{kind}")) for kind in ("webp", "gif", "heic", ""))


def testAPngNamedJpgIsTurnedAsThePngItIs(tmp_path) -> None:
    path = quarters(tmp_path / "a.png").rename(tmp_path / "a.jpg")
    rotateFile(path, right=True)
    assert corners(path) == turnedRight
    assert path.read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("contents, reason", [
    (b"RIFF\0\0\0\0WEBP", "not a JPEG, TIFF, PNG or BMP"),
    (b"\xff\xd8 not really", "not put together as a JPEG"),
    (b"\xff\xd8", "not put together as a JPEG"),
    (b"\x89PNG\r\n\x1a\n nothing more", "cannot be read as a picture"),
    (b"II*\0", "not put together as a TIFF"),
    (b"", "not a JPEG, TIFF, PNG or BMP"),
])
def testAFileThatCannotBeRotatedIsLeftAsItIs(tmp_path, contents, reason) -> None:
    path = tmp_path / "a.jpg"
    path.write_bytes(contents)
    with pytest.raises(ChangeRefused, match=reason):
        rotateFile(path, right=True)
    assert path.read_bytes() == contents


def testAPictureThatWouldComeOutDifferentIsNotSaved(tmp_path, monkeypatch) -> None:
    path = quarters(tmp_path / "a.png")
    before = path.read_bytes()
    other = quarters(tmp_path / "other.png", (32, 64)).read_bytes()
    monkeypatch.setattr(QByteArray, "data", lambda self: other)

    with pytest.raises(ChangeRefused, match="did not come out the same"):
        rotateFile(path, right=True)
    assert path.read_bytes() == before


def testAReadOnlyFileSaysHowToAllowIt(tmp_path) -> None:
    path = quarters(tmp_path / "a.jpg")
    path.chmod(0o444)
    try:
        with pytest.raises(ChangeRefused) as refusal:
            rotateFile(path, right=True)
    finally:
        path.chmod(0o666)
    message = describeRotateError(refusal.value, path)
    assert message.startswith("a.jpg could not be rotated.")
    assert "marked read-only" in message and "Untick Read-only" in message


def testAFileGoneSinceTheSearchSaysSo(tmp_path) -> None:
    path = tmp_path / "gone.jpg"
    with pytest.raises(FileNotFoundError) as caught:
        rotateFile(path, right=True)
    assert "no longer there" in describeRotateError(caught.value, path)
