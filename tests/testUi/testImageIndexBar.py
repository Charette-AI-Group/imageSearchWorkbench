"""Tests for the image descriptions bar in step 2 of Search Parameters."""

from __future__ import annotations

import pytest
from indexFixtures import ColourEmbedder, makePicture
from parametersViewHelpers import makeView, shutDownViews  # noqa: F401  (fixture)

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


def testTheBarSaysHowManyImagesAreDescribed(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    assert waitForCount(qtbot, bar) == (
        "None of the 2 images in the search folders are described yet.")


def testDescribingShowsProgressThenTheNewCount(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    waitForCount(qtbot, bar)
    with qtbot.waitSignal(bar.statusMessage, timeout=10000) as status:
        bar.describeButton.click()
        assert bar.stopButton.isVisibleTo(bar) and not bar.describeButton.isVisibleTo(bar)

    assert status.args[0].startswith("Described 2 images in")
    assert bar.describeButton.isVisibleTo(bar) and not bar.stopButton.isVisibleTo(bar)
    assert waitForCount(qtbot, bar) == "All 2 images in the search folders are described."


def testARunFinishedWhileHiddenIsCountedWhenShownAgain(qtbot, bar, tmp_path) -> None:
    bar.setFolder(pictures(tmp_path))
    waitForCount(qtbot, bar)
    with qtbot.waitSignal(bar.indexer.finished, timeout=10000):
        bar.describeButton.click()
        bar.setWanted(False)  # another kind of search chosen while it runs
        assert not bar.isHidden()  # a run stays shown, so it can be followed and stopped
    assert bar.isHidden()

    bar.setWanted(True)
    assert waitForCount(qtbot, bar) == "All 2 images in the search folders are described."


def testWithNoFolderTheBarSaysToChooseOne(qtbot, bar) -> None:
    bar.setFolder(FolderCriteria())
    assert bar.coverageLabel.text() == imageIndexBar.chooseFolderFirst
    with qtbot.waitSignal(bar.statusMessage) as status:
        bar.describeButton.click()
    assert status.args[0] == imageIndexBar.chooseFolderFirst


def testNothingIsDownloadedUnlessTheUserAgrees(qtbot, monkeypatch, tmp_path) -> None:
    indexer = ImageIndexer(makeEmbedder=ColourEmbedder)
    made = ImageIndexBar(indexer)
    qtbot.addWidget(made)
    made.setWanted(True)
    made.setFolder(pictures(tmp_path))
    asked: list[bool] = []
    monkeypatch.setattr(made, "confirmDownload", lambda: asked.append(True) or False)

    made.describeButton.click()

    assert asked and not indexer.isBusy()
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
        bar.describeButton.click()
    qtbot.waitUntil(lambda: not bar.indexer.isBusy(), timeout=10000)

    assert failed.args[0] == "Could Not Describe the Images"
    assert statuses == [] and bar.describeButton.isVisibleTo(bar)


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
