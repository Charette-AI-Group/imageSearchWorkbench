"""Tests for step 3 of the Search Parameters tab, Narrow It Down."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.ui.searchParameters.narrowSection import NarrowSection


@pytest.fixture
def section(qtbot) -> NarrowSection:
    made = NarrowSection()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    return made


def summaries(section: NarrowSection) -> list[str]:
    return [row.summaryLabel.text() for row in section.rows]


def testEveryFilterStartsFoldedAndLeavingEveryImageIn(section) -> None:
    assert (section.numberLabel.text(), section.title()) == ("3", "Narrow It Down")
    assert not any(row.isOpen() for row in section.rows)
    assert summaries(section) == ["Any date", "Any camera", "With or without a GPS location"]
    assert not any(row.summaryLabel.font().bold() for row in section.rows)


def testASetFilterSaysSoAndStandsOut(section) -> None:
    section.cameraMakeEdit.setText("Canon")
    assert summaries(section)[1] == 'Make contains "Canon"'
    assert section.cameraRow.summaryLabel.font().bold()
    assert not section.dateRow.summaryLabel.font().bold()


def testClickingTheSummaryOpensTheFilter(qtbot, section) -> None:
    assert not section.cameraMakeEdit.isVisible()
    qtbot.mouseClick(section.cameraRow.summaryLabel, Qt.MouseButton.LeftButton)
    assert section.cameraRow.isOpen() and section.cameraMakeEdit.isVisible()

    section.cameraRow.toggleButton.click()

    assert not section.cameraRow.isOpen() and not section.cameraMakeEdit.isVisible()


def testTheDatesWaitForFilterByDate(section) -> None:
    assert not section.fromDateEdit.isEnabled()
    section.filterByDateCheck.setChecked(True)
    assert section.fromDateEdit.isEnabled()
    assert summaries(section)[0].startswith("Taken ")


def testAFilterAppliesOnceSetWithNothingToTick(section) -> None:
    section.requireGpsCheck.setChecked(True)
    parameters = SearchParameters()
    section.applyTo(parameters)
    assert parameters.filters.requireGps


def testLoadingSaysOneChange(qtbot, section) -> None:
    changes: list[None] = []
    section.changed.connect(lambda: changes.append(None))
    parameters = SearchParameters()
    parameters.filters.cameraMake = "Fujifilm"
    parameters.filters.requireGps = True

    section.loadFrom(parameters)

    assert len(changes) == 1
    assert summaries(section)[1:] == ['Make contains "Fujifilm"',
                                      "Only images with a GPS location"]
