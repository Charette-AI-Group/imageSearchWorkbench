"""Tests for Cropped or Printed Copy: finding the image a picture was cut from."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QTransform
from searchFixtures import likeSearch, makePicture, saveCopy, stampOf

from imageSearchWorkbench.models.imageIndex import FileStamp
from imageSearchWorkbench.models.searchParameters import SimilarityMethod
from imageSearchWorkbench.services.croppedCopy import originalsSearch, toneFit
from imageSearchWorkbench.services.croppedCopy.detailFit import blurred
from imageSearchWorkbench.services.croppedCopy.placing import (
    greyArray,
    minShare,
    placedSize,
    waysUp,
)
from imageSearchWorkbench.services.croppedCopy.thumbnailStore import ThumbnailStore
from imageSearchWorkbench.services.duplicates.likeImageSearch import findLikeImage

byCrop = SimilarityMethod.croppedCopy


@pytest.fixture
def folder(qapp, tmp_path) -> Path:
    """Twelve photographs, 1.jpg to 12.jpg, some upright and one a wide panorama."""
    made = tmp_path / "folder"
    for seed in range(1, 12):
        makePicture(made / f"{seed}.jpg", seed, (180, 240) if seed % 4 == 0 else (240, 180))
    makePicture(made / "12.jpg", 12, (640, 80))
    return made


def printOf(photograph: Path, target: Path, part: tuple[float, float, float, float],
            turned: int = 0) -> Path:
    """A print of `part` (left, top, width, height, as shares) of a photograph, scanned.

    Its colours have faded to a warm tone, and it has a size of its own.
    """
    image = QImage(str(photograph))
    left, top, width, height = part
    image = image.copy(QRect(round(left * image.width()), round(top * image.height()),
                             round(width * image.width()), round(height * image.height())))
    image = image.scaled(image.width() * 3, image.height() * 3,
                         Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    painter = QPainter(image)
    painter.fillRect(image.rect(), QColor(255, 190, 120, 90))
    painter.end()
    if turned:
        image = image.transformed(QTransform().rotate(turned))
    target.parent.mkdir(parents=True, exist_ok=True)
    assert image.save(str(target), quality=85), target
    return target


def testAFadedCroppedPrintFindsItsPhotographOnly(folder, tmp_path) -> None:
    scan = printOf(folder / "5.jpg", tmp_path / "scan.jpg", (0.1, 0.05, 0.75, 0.8))

    outcome = findLikeImage(likeSearch(folder, scan, method=byCrop))

    assert outcome.images == [folder / "5.jpg"] and outcome.alike[0] >= 90
    assert outcome.compared == 12 and outcome.matchedCount == 1
    assert findLikeImage(likeSearch(folder, scan)).images == []  # Perceptual Hash misses it


def testAnUprightPrintCutFromAWidePhotographIsFound(folder, tmp_path) -> None:
    scan = printOf(folder / "7.jpg", tmp_path / "scan.jpg", (0.3, 0.0, 0.5, 1.0))
    assert findLikeImage(likeSearch(folder, scan, method=byCrop)).images == [folder / "7.jpg"]


@pytest.mark.parametrize("turned", [90, 270])
def testAPrintScannedSidewaysIsFound(folder, tmp_path, turned) -> None:
    scan = printOf(folder / "3.jpg", tmp_path / "scan.jpg", (0.05, 0.1, 0.9, 0.85), turned)
    assert findLikeImage(likeSearch(folder, scan, method=byCrop)).images == [folder / "3.jpg"]


def testAnExactCopyIsAHundredPercentAlike(folder, tmp_path) -> None:
    for name in ("6.jpg", "4.jpg"):  # one wide, one upright
        copy = tmp_path / name
        copy.write_bytes((folder / name).read_bytes())
        outcome = findLikeImage(likeSearch(folder, copy, percent=100, method=byCrop))
        assert outcome.images == [folder / name] and outcome.alike == [100]


def testAWholeCopyIsFoundToo(folder, tmp_path) -> None:
    for name in ("6.jpg", "12.jpg"):  # the panorama, thin as it is
        copy = saveCopy(folder / name, tmp_path / name, scale=0.8, quality=70)
        outcome = findLikeImage(likeSearch(folder, copy, method=byCrop))
        assert outcome.images == [folder / name]


def testAPictureWithNoOriginalFindsNone(folder, tmp_path) -> None:
    stranger = makePicture(tmp_path / "stranger.jpg", seed=99)
    outcome = findLikeImage(likeSearch(folder, stranger, method=byCrop))
    assert outcome.images == [] and outcome.matchedCount == 0 and outcome.compared == 12


def testABlankPictureFindsItsCopiesOnlyAndIsNeverFoundForAnother(folder, tmp_path) -> None:
    grey = QColor("#e0e0e0")
    for name, colour in (("blank.png", grey), ("folder/copy.png", grey),
                         ("folder/yellow.png", QColor("#ffe13c"))):  # as bright as the grey
        image = QImage(240, 180, QImage.Format.Format_RGB32)
        image.fill(colour)
        assert image.save(str(tmp_path / name))
    outcome = findLikeImage(likeSearch(folder, tmp_path / "blank.png", method=byCrop))
    assert outcome.images == [folder / "copy.png"] and outcome.alike == [100]
    scan = printOf(folder / "5.jpg", tmp_path / "scan.jpg", (0.1, 0.05, 0.75, 0.8))
    outcome = findLikeImage(likeSearch(folder, scan, method=byCrop))
    assert outcome.images == [folder / "5.jpg"] and outcome.compared == 14


def testImagesAreReadOnceAndOnlyChangedOnesAgain(folder, tmp_path, monkeypatch) -> None:
    read: list[str] = []
    original = originalsSearch.thumbnailOf

    def counting(path: Path) -> np.ndarray | None:
        read.append(path.name)
        return original(path)

    monkeypatch.setattr(originalsSearch, "thumbnailOf", counting)
    (folder / "broken.jpg").write_text("not a picture")
    search = likeSearch(folder, makePicture(tmp_path / "new.jpg", seed=2), method=byCrop)

    first = findLikeImage(search)
    assert len(read) == 13 and first.unreadableImages == 1 and first.compared == 12

    read.clear()
    makePicture(folder / "4.jpg", seed=44, size=(300, 200))
    again = findLikeImage(search)
    assert read == ["4.jpg"] and again.images == first.images
    assert again.unreadableImages == 1  # known not to be a picture, without trying it again


def testAStoppedSearchKeepsWhatItHasRead(folder, tmp_path) -> None:
    scan = printOf(folder / "5.jpg", tmp_path / "scan.jpg", (0.1, 0.05, 0.75, 0.8))
    asked = []

    def afterSome() -> bool:
        asked.append(True)
        return len(asked) > 20  # past the listing of the folder, among the reading

    outcome = findLikeImage(likeSearch(folder, scan, method=byCrop), afterSome)
    assert outcome.stopped and outcome.images == []
    store = ThumbnailStore(originalsSearch.appConfig.imageIndexDir
                           / originalsSearch.storeFileName)
    stamps = [stampOf(path) for path in folder.iterdir()]
    assert 0 < len(store.known(stamps)) < 12
    store.close()


def testStoppingWhileComparingEndsTheSearch(folder, tmp_path) -> None:
    scan = printOf(folder / "5.jpg", tmp_path / "scan.jpg", (0.1, 0.05, 0.75, 0.8))
    paths = sorted(folder.iterdir())
    thumbnails = [originalsSearch.thumbnailOf(path) for path in paths]
    picture = QImage(str(scan))
    calls = []

    def stopAt(count: int):
        calls.clear()
        return lambda: calls.append(True) or len(calls) >= count

    whole = originalsSearch.alikeByCrop(picture, paths, thumbnails, stopAt(10**9))
    needed = len(calls)
    assert whole is not None and needed > 30
    for count in (1, needed // 3, needed):  # in the first look, the second, and at its end
        assert originalsSearch.alikeByCrop(picture, paths, thumbnails, stopAt(count)) is None


def testAPictureThatCannotBeReadIsAFailure(folder, tmp_path) -> None:
    notes = tmp_path / "notes.jpg"
    notes.write_text("not a picture")
    outcome = findLikeImage(likeSearch(folder, notes, method=byCrop))
    assert "notes.jpg could not be read as a picture" in outcome.failure


def testAnImageDeletedSinceItWasReadIsPassedOver(folder, tmp_path) -> None:
    scan = printOf(folder / "5.jpg", tmp_path / "scan.jpg", (0.1, 0.05, 0.75, 0.8))
    paths = sorted(folder.iterdir())
    thumbnails = [originalsSearch.thumbnailOf(path) for path in paths]
    (folder / "5.jpg").unlink()
    percents = originalsSearch.alikeByCrop(QImage(str(scan)), paths, thumbnails, lambda: False)
    assert percents[paths.index(folder / "5.jpg")] == originalsSearch.notLookedAt
    assert percents.max() < 90


# --------------------------------------------------------------- its parts --

def testAPictureIsNotLaidWhereItWouldBeAFewPixels(qapp) -> None:
    upright = QImage(60, 90, QImage.Format.Format_RGB32)
    wide = QImage(640, 80, QImage.Format.Format_RGB32)
    assert placedSize(upright, 128, 96, 1.0) == (64, 96)
    assert placedSize(upright, 128, 16, 1.0) is None  # 11 x 16 px, in a panorama
    assert placedSize(wide, 128, 16, 1.0) == (128, 16)  # the panorama's own copy
    width, height = placedSize(upright, 128, 96, 0.6)
    assert width * height >= minShare * 128**2


def testAPictureIsTurnedOnlyForImagesItLiesAcross(qapp) -> None:
    upright = QImage(60, 90, QImage.Format.Format_RGB32)
    assert [(way.width(), way.height()) for way in waysUp(upright, 96, 128)] == [(60, 90)]
    assert [(way.width(), way.height()) for way in waysUp(upright, 128, 96)] == [
        (60, 90), (90, 60), (90, 60)]


def testTransparentPartsCountAsWhite(qapp) -> None:
    image = QImage(7, 3, QImage.Format.Format_ARGB32)  # rows padded to four bytes
    image.fill(QColor(0, 0, 0, 0))
    image.setPixelColor(6, 2, QColor(0, 0, 0))
    grey = greyArray(image)
    assert grey.shape == (3, 7) and grey[2, 6] == 0 and grey[0, 0] == 255


def testHalvingTakesTheMeanOfFourPixels() -> None:
    images = np.array([[[0, 4, 8], [4, 8, 8], [100, 100, 200]]], dtype=np.uint8)
    assert toneFit.halved(images).tolist() == [[[4, 8], [100, 200]]]  # an odd edge is doubled


def testABlurKeepsTheSizeAndAFlatPictureFlat() -> None:
    levels = blurred(np.full((20, 30), 7.0), 4.0)
    assert levels.shape == (20, 30) and np.allclose(levels, 7.0)


def testThumbnailsComeBackForTheVeryFilesTheyWereReadFrom(tmp_path) -> None:
    store = ThumbnailStore(tmp_path / "thumbnails.sqlite")
    kept = FileStamp(Path("C:/photos/a.jpg"), 100.25, 2000)
    broken = FileStamp(Path("C:/photos/b.jpg"), 100.0, 10)
    changed = FileStamp(Path("C:/photos/c.jpg"), 100.0, 3000)
    levels = np.arange(12, dtype=np.uint8).reshape(3, 4)
    store.put(kept, levels)
    store.put(broken, None)
    store.put(changed, levels)
    store.close()

    again = ThumbnailStore(tmp_path / "thumbnails.sqlite")
    known = again.known([kept, broken, FileStamp(changed.path, 200.0, 3000)])
    again.close()

    first, second = known.values()  # the changed file is read again
    assert first.tolist() == levels.tolist() and second is None
