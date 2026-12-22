"""Tests for the image index bar in step 2 of Search Parameters."""

from __future__ import annotations

import pytest
from indexFixtures import ColourEmbedder, makePicture
from parametersViewHelpers import makeView, shutDownViews  # noqa: F401  (fixture)

from imageSearchWorkbench.models.imageIndex import ModelFile
from imageSearchWorkbench.models.searchParameters import (
    FolderCriteria,
    SearchKind,
    SimilarityMethod,
)
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.imageIndex.imageIndexer import ImageIndexer
from imageSearchWorkbench.ui.imageIndex import imageIndexBar
from imageSearchWorkbench.ui.imageIndex.imageIndexBar import ImageIndexBar


@pytest.fixture
def installed(monkeypatch) -> None:
    monkeypatch.setattr(modelFiles, "isInstalled", lambda model: True)


@pytest.fixture
def bar(qtbot, installed):
    made = ImageIndexBar(ImageIndexer(makeEmbedder=ColourEmbedder))
    qtbot.addWidget(made)
    made.setWanted(True)
    yield made
    made.shutDown(5000)


def pictures(tmp_path, count: int = 2) -> FolderCriteria:
    for number in range(count):
        makePicture(tmp_path / f"{number}.png", "#336699")
    return FolderCriteria(folders=[tmp_path])


def waitForCount(qtbot, bar: ImageIndexBar) -> str:
    qtbot.waitUntil(lambda: bar.coverageLabel.text() != imageIndexBar.countingText,
                    timeout=10000)
    return bar.coverageLabel.text()


def testTheBoxIsAnIndexOfNumbersNotDescriptionsInWords(bar) -> None:
    """"Image Descriptions" and "Describe Images" sent people looking for where to type."""
    assert bar.titleLabel.text() == "Image Index"
    assert bar.indexButton.text() == "Index Images"
    assert "numbers rather than words" in bar.hintLabel.text()


def testTheBarSaysHowManyImagesAreIndexed(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    assert waitForCount(qtbot, bar) == (
        "None of the 2 images in the search folders are indexed yet.")


def testIndexingShowsProgressThenTheNewCount(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    waitForCount(qtbot, bar)
    with qtbot.waitSignal(bar.statusMessage, timeout=10000) as status:
        bar.indexButton.click()
        assert bar.stopButton.isVisibleTo(bar) and not bar.indexButton.isVisibleTo(bar)

    assert status.args[0].startswith("Indexed 2 images in")
    assert bar.indexButton.isVisibleTo(bar) and not bar.stopButton.isVisibleTo(bar)
    assert waitForCount(qtbot, bar) == "All 2 images in the search folders are indexed."


def testARunFinishedWhileHiddenIsCountedWhenShownAgain(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    waitForCount(qtbot, bar)
    with qtbot.waitSignal(bar.indexer.finished, timeout=10000):
        bar.indexButton.click()
        bar.setWanted(False)  # another kind of search chosen while it runs
        assert not bar.isHidden()  # a run stays shown, so it can be followed and stopped
    assert bar.isHidden()

    bar.setWanted(True)
    assert waitForCount(qtbot, bar) == "All 2 images in the search folders are indexed."


def testWithNoFolderTheBarSaysToChooseOne(qtbot, bar) -> None:
    bar.setFolder(FolderCriteria())
    assert bar.coverageLabel.text() == imageIndexBar.chooseFolderFirst
    with qtbot.waitSignal(bar.statusMessage) as status:
        bar.indexButton.click()
    assert status.args[0] == imageIndexBar.chooseFolderFirst


def testNothingIsDownloadedUnlessTheUserAgrees(qtbot, monkeypatch, tmp_path) -> None:
    indexer = ImageIndexer(makeEmbedder=ColourEmbedder)
    made = ImageIndexBar(indexer)
    qtbot.addWidget(made)
    made.setWanted(True)
    made.setFolder(pictures(tmp_path))
    asked: list[list[ModelFile]] = []
    monkeypatch.setattr(made, "confirmDownload", lambda files: asked.append(files) or False)

    made.indexButton.click()

    assert asked == [[indexer.model.imageFile]] and not indexer.isBusy()
    assert "downloads the AI model" in waitForCount(qtbot, made)
    made.shutDown(5000)


def testAFailedRunGoesToADialogNotTheStatusBar(qtbot, bar, tmp_path) -> None:
    def broken():
        raise RuntimeError("bad file")

    bar.indexer.makeEmbedder = broken
    bar.setFolder(pictures(tmp_path))
    statuses: list[str] = []
    bar.statusMessage.connect(statuses.append)
    with qtbot.waitSignal(bar.errorMessage, timeout=10000) as failed:
        bar.indexButton.click()
    qtbot.waitUntil(lambda: not bar.indexer.isBusy(), timeout=10000)

    assert failed.args[0] == "Could Not Index the Images"
    assert statuses == [] and bar.indexButton.isVisibleTo(bar)


def testTheBarShowsOnlyForSearchesThatCompareWhatImagesShow(qtbot, installed) -> None:
    section = makeView(qtbot).lookForSection
    shown = {}
    for kind in SearchKind:
        section.setKind(kind)
        shown[kind] = section.indexBar.isVisibleTo(section)
    assert shown == {SearchKind.anything: False, SearchKind.duplicates: False,
                     SearchKind.similarTo: False, SearchKind.description: True}

    section.setKind(SearchKind.duplicates)
    combo = section.similarityPanel.methodCombo
    combo.setCurrentIndex(combo.findData(SimilarityMethod.aiEmbedding))
    assert section.indexBar.isVisibleTo(section)


def testTheTabPassesErrorsAndStatusOn(qtbot, installed) -> None:
    view = makeView(qtbot)
    with qtbot.waitSignal(view.errorMessage) as failed:
        view.lookForSection.indexBar.errorMessage.emit("Title", "Message")
    assert failed.args == ["Title", "Message"]
    with qtbot.waitSignal(view.statusMessage) as status:
        view.lookForSection.indexBar.statusMessage.emit("Done")
    assert status.args == ["Done"]


def testWithDescribeItTheBoxOffersTheTextHalfToo(qtbot, bar, monkeypatch, tmp_path) -> None:
    bar.setWanted(True, withText=True)
    bar.setFolder(pictures(tmp_path))
    assert waitForCount(qtbot, bar).endswith(
        "Describe It also needs the AI model's text half (255 MB): Index Images downloads it "
        "first.")
    asked: list[list[ModelFile]] = []
    monkeypatch.setattr(bar, "confirmDownload", lambda files: asked.append(files) or False)

    bar.indexButton.click()

    assert asked == [list(bar.indexer.model.text.files())] and not bar.indexer.isBusy()
    bar.setWanted(True, withText=False)  # Duplicates again: no text half needed
    assert "text half" not in bar.coverageLabel.text()


def testImagesRotatedOrDeletedAreCountedAgainOnceTheBoxIsOnScreen(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    waitForCount(qtbot, bar)
    bar.show()
    bar.hide()  # its tab is behind the results
    (tmp_path / "0.png").unlink()

    bar.imagesChanged()
    assert "2 images" in bar.coverageLabel.text()

    bar.show()
    assert "1 image " in waitForCount(qtbot, bar)
