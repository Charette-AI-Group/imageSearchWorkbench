"""Tests for step 2 of the Search Parameters tab, What to Look For."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontInfo, QPalette
from PySide6.QtWidgets import QComboBox, QFrame, QLabel

from imageSearchWorkbench.models.searchParameters import (
    SearchKind,
    SearchParameters,
    TextSearchCriteria,
)
from imageSearchWorkbench.services.fileNamePatternService import fileNameMatches
from imageSearchWorkbench.ui.searchParameters import lookForSection
from imageSearchWorkbench.ui.searchParameters.fileNameBox import nameSymbols
from imageSearchWorkbench.ui.searchParameters.lookForSection import LookForSection
from imageSearchWorkbench.ui.searchParameters.narrowSection import NarrowSection


@pytest.fixture
def section(qtbot) -> LookForSection:
    made = LookForSection()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    return made


def turnOn(section: LookForSection) -> None:
    """Tick Also Search by What Images Show, as a click would."""
    section.byContentCheck.click()


def testTheStepIsMarkedOptionalAsStep3Is(qtbot, section) -> None:
    """Left as it is - no name, the box unticked - the search lists every image."""
    narrow = NarrowSection()
    qtbot.addWidget(narrow)
    assert section.hintLabel.text() == narrow.hintLabel.text() == "Optional"
    assert section.hintLabel.foregroundRole() == narrow.hintLabel.foregroundRole()


def testTheNameCountIsGreyNotTheBlueOfALink(section) -> None:
    box = section.nameBox
    assert box.countLabel.foregroundRole() == QPalette.ColorRole.PlaceholderText
    assert box.countLabel.foregroundRole() != QPalette.ColorRole.Link  # Details' blue


def testFileNameContainsComesFirst(section) -> None:
    assert (section.numberLabel.text(), section.title()) == ("2", "What to Look For")
    assert section.bodyLayout.itemAt(0).widget() is section.nameBox
    assert section.nameBox.nameEdit.font().pointSizeF() > section.font().pointSizeF()


def testTheSymbolsItTakesAreAlwaysInViewEachApart(section) -> None:
    box = section.nameBox
    assert box.symbolsRow.isVisible()
    assert [key.text() for key in box.symbolKeys] == ["*", "?", ";"]
    assert [meaning.text() for meaning in box.symbolMeanings] == [
        "any characters", "one character", "or: either name matches"]
    dividers = box.symbolsRow.findChildren(QFrame, "symbolDivider")
    assert len(dividers) == 2  # between the three, not around them


def testEachSymbolStandsOutFromWhatItDoes(section) -> None:
    box = section.nameBox
    for key, meaning in zip(box.symbolKeys, box.symbolMeanings, strict=True):
        assert key.font().bold() and not meaning.font().bold()
        assert key.font().pointSizeF() > meaning.font().pointSizeF()
        assert QFontInfo(key.font()).fixedPitch()  # * ? ; each as wide as a letter


def testEachSymbolsExampleIsWhatTheSearchDoes() -> None:
    """The examples shown when pointing at a symbol, run through the real matching."""
    examples = {
        "*": [("Louise*Francois", "Louise and Francois 1998.jpg", True),
              ("Louise*Francois", "Francois and Louise.jpg", False)],
        "?": [("Gr?y", "Gray sky.jpg", True), ("Gr?y", "Grey sky.jpg", True)],
        ";": [("Andy;Andie", "Andy at the lake.jpg", True),
              ("Andy;Andie", "andie 2004.jpg", True)],
    }
    for symbol in nameSymbols:
        for text, fileName, kept in examples[symbol.key]:
            assert text in symbol.example
            assert fileNameMatches(fileName, text) is kept, (text, fileName)


def testTheFileNameTextIsTrimmedAndOptional(section) -> None:
    parameters = SearchParameters()
    section.applyTo(parameters)
    assert parameters.fileNameText == ""

    section.nameBox.setText("  IMG_2041  ")
    section.applyTo(parameters)

    assert parameters.fileNameText == "IMG_2041"


def testTheBoxHeadsTheCardsAndIsOffAtFirst(section) -> None:
    check = section.byContentCheck
    layout = section.bodyLayout
    position = layout.indexOf(check)
    assert check.text() == "Also Search by What Images Show"
    assert layout.itemAt(position + 1).layout().itemAt(0).widget() is (
        section.cards[SearchKind.duplicates])
    assert list(section.cards) == [SearchKind.duplicates, SearchKind.similarTo,
                                   SearchKind.description]  # no Anything card
    assert not check.isChecked() and section.kind() == SearchKind.anything
    assert not any(card.isEnabled() for card in section.cards.values())
    assert section.optionsStack.currentWidget() is section.anythingPage


def testTickingTheBoxTurnsTheCardsOnAndOffKeepingTheChoice(section) -> None:
    turnOn(section)
    assert all(card.isEnabled() for card in section.cards.values())
    assert section.kind() == SearchKind.duplicates  # the first, until another is chosen
    assert section.similarityPanel.isVisible()

    section.cards[SearchKind.similarTo].click()
    section.byContentCheck.click()

    assert section.kind() == SearchKind.anything
    assert not any(card.isEnabled() for card in section.cards.values())
    assert section.optionsStack.currentWidget() is section.anythingPage
    assert not section.similarityPanel.isVisible()

    section.byContentCheck.click()

    assert section.kind() == SearchKind.similarTo


def testTheOptionsSpanTheSectionAfterTheCardsAreTurnedOffAndOn(qtbot, section) -> None:
    """adjustSize() once left them at their own width, a third of the section."""
    section.resize(950, 700)
    turnOn(section)
    section.cards[SearchKind.similarTo].click()
    qtbot.waitUntil(lambda: section.optionsStack.width() == section.nameBox.width(),
                    timeout=2000)


def testComingSoonTurnsGreyWithItsCard(section) -> None:
    badge = section.cards[SearchKind.description].badgeLabel
    assert badge.foregroundRole() == QPalette.ColorRole.PlaceholderText  # off: muted
    turnOn(section)
    assert badge.foregroundRole() == QPalette.ColorRole.Link


def channels(colour: QColor) -> tuple[int, int, int]:
    return colour.red(), colour.green(), colour.blue()


def isOutlinedInTheGreyOfItsLines(card) -> bool:
    """The edge as painted: the half-clear grey of the line under the title, over the card."""
    picture = card.grab().toImage()
    edge = picture.pixelColor(picture.width() // 2, 0)
    inside = picture.pixelColor(picture.width() // 2, 5)
    grey = card.palette().color(QPalette.ColorRole.PlaceholderText)
    painted = [round(g * grey.alphaF() + i * (1 - grey.alphaF()))
               for g, i in zip(channels(grey), channels(inside), strict=True)]
    return all(abs(e - p) <= 8 for e, p in zip(channels(edge), painted, strict=True))


def testCardsNotChosenAreOutlinedInTheGreyOfTheLineUnderTheirTitle(
        qtbot, qapp, observableColorScheme) -> None:
    """Outlined in the palette's mid, they had no edge on a dark theme, on or off."""
    if not observableColorScheme:
        pytest.skip("this platform plugin does not paint a forced colour scheme")
    qapp.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    made = LookForSection()
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    assert all(isOutlinedInTheGreyOfItsLines(card) for card in made.cards.values())  # off

    turnOn(made)

    assert made.cards[SearchKind.duplicates].isChecked()
    assert isOutlinedInTheGreyOfItsLines(made.cards[SearchKind.similarTo])
    assert isOutlinedInTheGreyOfItsLines(made.cards[SearchKind.description])
    assert not isOutlinedInTheGreyOfItsLines(made.cards[SearchKind.duplicates])  # accent


def testTickingTheBoxIsAChange(qtbot, section) -> None:
    with qtbot.waitSignal(section.changed):
        turnOn(section)
    with qtbot.waitSignal(section.changed):
        section.byContentCheck.click()


def testLoadingAKindTicksTheBoxAndLoadingAnythingClearsIt(section) -> None:
    parameters = SearchParameters()
    parameters.kind = SearchKind.description
    section.loadFrom(parameters)
    assert section.byContentCheck.isChecked()
    assert section.cards[SearchKind.description].isChecked()

    section.loadFrom(SearchParameters())

    assert not section.byContentCheck.isChecked()
    assert section.kind() == SearchKind.anything


def testTheCardsAreOneChoice(section) -> None:
    turnOn(section)
    section.cards[SearchKind.duplicates].click()
    section.cards[SearchKind.description].click()
    assert [kind for kind, card in section.cards.items() if card.isChecked()] == [
        SearchKind.description]


def testOnlyTheChosenKindsOptionsAreShown(section) -> None:
    panel = section.similarityPanel
    turnOn(section)
    section.cards[SearchKind.duplicates].click()
    assert panel.isVisible() and not panel.referenceRow.isVisible()

    section.cards[SearchKind.similarTo].click()
    assert panel.referenceRow.isVisible()

    section.cards[SearchKind.description].click()
    assert section.descriptionPanel.isVisible() and not panel.isVisible()


def testEveryKindOfSearchWorksNow(section) -> None:
    assert not any(card.badgeLabel.isVisible() for card in section.cards.values())


def testWithNoBadgeACardIsAsTallAsItsTwoRows(section) -> None:
    for card in section.cards.values():
        layout = card.layout()
        margins = layout.contentsMargins()
        rows = (card.titleLabel.sizeHint().height() + layout.spacing()
                + card.descriptionLabel.sizeHint().height())
        assert card.height() == margins.top() + rows + margins.bottom()


def testAKindStillBeingDevelopedSaysSo(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(lookForSection, "comingSoon", {SearchKind.description})
    made = LookForSection()
    qtbot.addWidget(made)
    made.show()

    badges = {kind: card.badgeLabel.isVisible() for kind, card in made.cards.items()}
    assert badges == {SearchKind.duplicates: False, SearchKind.similarTo: False,
                      SearchKind.description: True}
    assert made.cards[SearchKind.description].badgeLabel.text() == "Coming Soon"
    # The others keep its room empty, so the row stays even.
    heights = {card.height() for card in made.cards.values()}
    badged = made.cards[SearchKind.description]
    assert heights == {badged.sizeHint().height()}
    assert badged.height() > badged.titleLabel.height() + badged.descriptionLabel.height() + 16


def testUsingAPictureMakesTheSearchLikeAnImage(qtbot, section, tmp_path) -> None:
    panel = section.similarityPanel
    panel.thresholdSlider.setValue(60)

    with qtbot.waitSignal(section.changed):
        section.usePicture(tmp_path / "new.jpg", atLeastPercent=90)

    assert section.kind() == SearchKind.similarTo and section.byContentCheck.isChecked()
    assert panel.referenceEdit.text() == str(tmp_path / "new.jpg")
    assert panel.thresholdSlider.value() == 90
    panel.thresholdSlider.setValue(97)
    section.usePicture(tmp_path / "other.jpg", atLeastPercent=90)
    assert panel.thresholdSlider.value() == 97  # already stricter: left as it is


def testChoosingACardIsAChange(qtbot, section) -> None:
    turnOn(section)
    with qtbot.waitSignal(section.changed):
        section.cards[SearchKind.similarTo].click()


def testHowAlikeIsSaidInWords(section) -> None:
    panel = section.similarityPanel
    panel.thresholdSlider.setValue(66)
    assert panel.thresholdValueLabel.text() == "66 % alike"


def testTheMethodWaitsUnderMoreOptions(section) -> None:
    turnOn(section)
    section.cards[SearchKind.duplicates].click()
    panel = section.similarityPanel
    assert not panel.methodCombo.isVisible()

    panel.moreOptions.toggleButton.click()

    assert panel.methodCombo.isVisible()


def testMaximumResultsIsUnderMoreOptionsBelowTheMethodForLikeAnImageOnly(section) -> None:
    panel = section.similarityPanel
    panel.moreOptions.toggleButton.click()
    turnOn(section)
    section.cards[SearchKind.similarTo].click()
    form = panel.optionsForm
    assert form.getWidgetPosition(panel.maxResultsSpin)[0] == (
        form.getWidgetPosition(panel.methodCombo)[0] + 1)
    assert panel.maxResultsSpin.isVisible() and panel.maxResultsSpin.value() == 5
    assert form.labelForField(panel.maxResultsSpin).text() == "Maximum Results:"

    section.cards[SearchKind.duplicates].click()

    assert panel.methodCombo.isVisible() and not panel.maxResultsSpin.isVisible()


def testMaximumResultsRoundTripsAndIsAChange(qtbot, section) -> None:
    parameters = SearchParameters()
    parameters.kind = SearchKind.similarTo
    parameters.similarity.maxResults = 12
    section.loadFrom(parameters)
    assert section.similarityPanel.maxResultsSpin.value() == 12

    with qtbot.waitSignal(section.changed):
        section.similarityPanel.maxResultsSpin.setValue(3)

    read = SearchParameters()
    section.applyTo(read)
    assert read.similarity.maxResults == 3


def testEveryKindRoundTrips(section) -> None:
    for kind in SearchKind:
        parameters = SearchParameters()
        parameters.kind = kind
        section.loadFrom(parameters)
        read = SearchParameters()
        section.applyTo(read)
        assert read.kind == kind


def testDetailsEndsTheSymbolsAndAsksForTheirSectionOfTheManual(qtbot, section) -> None:
    box = section.nameBox
    layout = box.symbolsRow.layout()
    assert layout.itemAt(layout.count() - 1).widget() is box.detailsLink
    assert box.detailsLink.isVisible() and "Details" in box.detailsLink.text()
    with qtbot.waitSignal(box.manualRequested) as asked:
        box.detailsLink.linkActivated.emit("#file-name-contains")
    assert asked.args == ["file-name-contains"]


def testDescribeItTellsTheIndexBoxItNeedsTheTextHalfToo(section) -> None:
    turnOn(section)
    section.cards[SearchKind.description].click()
    assert section.indexBar.wanted and section.indexBar.withText

    section.cards[SearchKind.duplicates].click()
    assert not section.indexBar.withText


def testDescribeItsOnlyOptionIsMaximumResults(section) -> None:
    panel = section.descriptionPanel
    assert not panel.findChildren(QComboBox)  # the index's own model: no choice to make
    assert "in English" in panel.findChild(QLabel).text()
    criteria = TextSearchCriteria(query="a red canoe", maxResults=12)

    panel.loadFrom(criteria)
    read = TextSearchCriteria()
    panel.applyTo(read)

    assert read == criteria and panel.maxResultsSpin.value() == 12
