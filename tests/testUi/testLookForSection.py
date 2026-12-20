"""Tests for step 2 of the Search Parameters tab, What to Look For."""

from __future__ import annotations

import pytest

from imageSearchWorkbench.models.searchParameters import SearchKind, SearchParameters
from imageSearchWorkbench.ui.searchParameters.fileNameBox import symbolsText
from imageSearchWorkbench.ui.searchParameters.lookForSection import LookForSection


@pytest.fixture
def section(qtbot) -> LookForSection:
    made = LookForSection()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    return made


def testFileNameContainsComesFirst(section) -> None:
    assert (section.numberLabel.text(), section.title()) == ("2", "What to Look For")
    assert section.bodyLayout.itemAt(0).widget() is section.nameBox
    assert section.nameBox.nameEdit.font().pointSizeF() > section.font().pointSizeF()


def testTheSymbolsItTakesAreAlwaysInView(section) -> None:
    assert section.nameBox.symbolsLabel.isVisible()
    assert section.nameBox.symbolsLabel.text() == symbolsText


def testTheFileNameTextIsTrimmedAndOptional(section) -> None:
    parameters = SearchParameters()
    section.applyTo(parameters)
    assert parameters.fileNameText == ""

    section.nameBox.setText("  IMG_2041  ")
    section.applyTo(parameters)

    assert parameters.fileNameText == "IMG_2041"


def testAnythingIsChosenAtFirst(section) -> None:
    assert section.kind() == SearchKind.anything
    assert section.cards[SearchKind.anything].isChecked()
    assert section.optionsStack.currentWidget() is section.anythingPage


def testTheCardsAreOneChoice(section) -> None:
    section.cards[SearchKind.duplicates].click()
    section.cards[SearchKind.description].click()
    assert [kind for kind, card in section.cards.items() if card.isChecked()] == [
        SearchKind.description]


def testOnlyTheChosenKindsOptionsAreShown(section) -> None:
    panel = section.similarityPanel
    section.cards[SearchKind.duplicates].click()
    assert panel.isVisible() and not panel.referenceRow.isVisible()

    section.cards[SearchKind.similarTo].click()
    assert panel.referenceRow.isVisible()

    section.cards[SearchKind.description].click()
    assert section.descriptionPanel.isVisible() and not panel.isVisible()


def testKindsStillBeingDevelopedSaySo(section) -> None:
    badges = {kind: card.badgeLabel.isVisible() for kind, card in section.cards.items()}
    assert badges == {SearchKind.anything: False, SearchKind.duplicates: True,
                      SearchKind.similarTo: True, SearchKind.description: True}
    assert section.cards[SearchKind.duplicates].badgeLabel.text() == "Coming Soon"


def testChoosingACardIsAChange(qtbot, section) -> None:
    with qtbot.waitSignal(section.changed):
        section.cards[SearchKind.similarTo].click()


def testHowAlikeIsSaidInWords(section) -> None:
    panel = section.similarityPanel
    panel.thresholdSlider.setValue(66)
    assert panel.thresholdValueLabel.text() == "66 % alike"


def testTheMethodWaitsUnderMoreOptions(section) -> None:
    section.cards[SearchKind.duplicates].click()
    panel = section.similarityPanel
    assert not panel.methodCombo.isVisible()

    panel.moreOptions.toggleButton.click()

    assert panel.methodCombo.isVisible()


def testEveryKindRoundTrips(section) -> None:
    for kind in SearchKind:
        parameters = SearchParameters()
        parameters.kind = kind
        section.loadFrom(parameters)
        read = SearchParameters()
        section.applyTo(read)
        assert read.kind == kind
