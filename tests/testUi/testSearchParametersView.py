"""Tests for the Search Parameters tab and its sections."""

from __future__ import annotations

import datetime

from searchFixtures import everythingSet

from imagesSearchTool.models.searchParameters import (
    SearchParameters,
    SimilarityMethod,
    SimilarityMode,
)
from imagesSearchTool.services import searchParametersService
from imagesSearchTool.ui.searchParameters.searchParametersView import SearchParametersView
from imagesSearchTool.ui.searchParameters.searchSection import SearchSection


def makeView(qtbot) -> SearchParametersView:
    view = SearchParametersView()
    qtbot.addWidget(view)
    return view


def testEverySectionIsShownInOrder(qtbot) -> None:
    view = makeView(qtbot)
    titles = [section.title() for section in view.sections]
    assert titles == [
        "Search Folders",
        "Date and EXIF Data",
        "Similar or Duplicate Images",
        "Search by Text Description (AI Model)",
    ]
    assert all(isinstance(section, SearchSection) for section in view.sections)


def testTheOptionalSectionsStartOff(qtbot) -> None:
    view = makeView(qtbot)
    assert not view.folderSection.isCheckable()
    for section in view.sections[1:]:
        assert section.isCheckable() and not section.isChecked()


def testTheFormReadsBackWhatItWasGiven(qtbot, tmp_path) -> None:
    """Every control round-trips, so no section loses a value on its way to a search."""
    view = makeView(qtbot)
    parameters = everythingSet(tmp_path)

    view.loadParameters(parameters)

    assert view.parameters() == parameters


def testAFolderIsListedOnce(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path, tmp_path])
    view.folderSection.addFolders([tmp_path])
    assert view.folderSection.folders() == [tmp_path]


def testRemoveSelectedNeedsASelection(qtbot, tmp_path) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.folderSection
    section.addFolders([tmp_path / "a", tmp_path / "b"])
    assert not section.removeFolderButton.isEnabled()

    section.folderList.setCurrentRow(0)
    section.removeFolderButton.click()

    assert section.folders() == [tmp_path / "b"]


def testTheReferenceImageIsOnlyAskedForWhenComparingToOne(qtbot) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.similaritySection
    section.setChecked(True)
    assert not section.referenceEdit.isEnabled()

    section.similarRadio.setChecked(True)

    assert section.referenceEdit.isEnabled()


def testTheThresholdSliderAndBoxAgree(qtbot) -> None:
    view = makeView(qtbot)  # kept: the view owns the section
    section = view.similaritySection
    section.thresholdSlider.setValue(66)
    assert section.thresholdSpin.value() == 66


def testStartSearchSendsTheCheckedParametersAndRemembersThem(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.dateExifSection.setChecked(True)
    view.dateExifSection.cameraMakeEdit.setText("Nikon")

    with qtbot.waitSignal(view.searchRequested) as sent:
        view.startSearchButton.click()

    parameters = sent.args[0]
    assert parameters.folder.folders == [tmp_path]
    assert parameters.dateExif.enabled and parameters.dateExif.cameraMake == "Nikon"
    assert searchParametersService.loadParameters() == parameters


def testAProblemIsReportedNotSent(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.folderSection.addFolders([tmp_path])
    view.textSearchSection.setChecked(True)
    sent: list[object] = []
    view.searchRequested.connect(sent.append)

    with qtbot.waitSignal(view.statusMessage) as status:
        view.startSearchButton.click()

    assert sent == []
    assert status.args == ["Type a description to search for."]


def testTheLastSearchIsThereOnTheNextLaunch(qtbot, tmp_path) -> None:
    saved = SearchParameters()
    saved.folder.folders = [tmp_path]
    saved.similarity.enabled = True
    saved.similarity.mode = SimilarityMode.duplicates
    saved.similarity.method = SimilarityMethod.aiEmbedding
    saved.dateExif.toDate = datetime.date(2026, 6, 30)
    searchParametersService.saveParameters(saved)

    assert makeView(qtbot).parameters() == saved


def testResetPutsTheDefaultsBack(qtbot, tmp_path) -> None:
    view = makeView(qtbot)
    view.loadParameters(everythingSet(tmp_path))

    view.resetButton.click()

    assert view.parameters() == SearchParameters()
