"""Tests for the options of Duplicates and Like an Image."""

from __future__ import annotations

from pathlib import Path

import pytest

from imageSearchWorkbench.models.searchParameters import (
    SearchKind,
    SearchParameters,
    SimilarityCriteria,
    SimilarityMethod,
)
from imageSearchWorkbench.services.searchParametersService import methodsOffered
from imageSearchWorkbench.ui.searchParameters.lookForSection import LookForSection
from imageSearchWorkbench.ui.searchParameters.similarityPanel import (
    SimilarityPanel,
    cropHint,
    hints,
)

byHash, byAi = SimilarityMethod.perceptualHash, SimilarityMethod.aiEmbedding
byCrop = SimilarityMethod.croppedCopy


@pytest.fixture
def panel(qtbot) -> SimilarityPanel:
    made = SimilarityPanel()
    qtbot.addWidget(made)
    return made


def offered(panel: SimilarityPanel) -> list[SimilarityMethod]:
    combo = panel.methodCombo
    return [combo.itemData(index) for index in range(combo.count())]


def choose(panel: SimilarityPanel, method: SimilarityMethod) -> None:
    panel.methodCombo.setCurrentIndex(panel.methodCombo.findData(method))


def saved(panel: SimilarityPanel) -> tuple[SimilarityMethod, SimilarityMethod]:
    """The methods saved for Duplicates and for Like an Image."""
    criteria = SimilarityCriteria()
    panel.applyTo(criteria)
    return criteria.duplicatesMethod, criteria.likeMethod


def testLikeAnImageStartsOnCroppedOrPrintedCopyListedFirst(panel) -> None:
    panel.setKind(SearchKind.similarTo)
    combo = panel.methodCombo
    assert [combo.itemText(index) for index in range(combo.count())] == [
        "Cropped or Printed Copy", "AI Image Embeddings", "Perceptual Hash"]
    assert combo.currentText() == "Cropped or Printed Copy"
    assert panel.hintLabel.text() == cropHint


def testDuplicatesStartsOnPerceptualHashAndDoesNotOfferTheOther(panel) -> None:
    panel.setKind(SearchKind.duplicates)
    assert offered(panel) == [byHash, byAi]
    assert panel.methodCombo.currentData() == byHash


def testTheFirstMethodOfferedIsTheDefault() -> None:
    criteria = SimilarityCriteria()
    assert methodsOffered[SearchKind.duplicates][0] == criteria.duplicatesMethod
    assert methodsOffered[SearchKind.similarTo][0] == criteria.likeMethod


def testEachKindKeepsItsOwnMethod(qtbot, panel) -> None:
    panel.setKind(SearchKind.duplicates)
    choose(panel, byAi)
    with qtbot.assertNotEmitted(panel.changed):  # going between cards is not a choice of method
        panel.setKind(SearchKind.similarTo)
    assert panel.methodCombo.currentData() == byCrop and saved(panel) == (byAi, byCrop)

    choose(panel, byHash)
    panel.setKind(SearchKind.duplicates)
    assert panel.methodCombo.currentData() == byAi and saved(panel) == (byAi, byHash)


def testAMethodDuplicatesCannotUseIsNotTakenFromASave(panel) -> None:
    panel.loadFrom(SimilarityCriteria(duplicatesMethod=byCrop))
    assert saved(panel) == (byHash, byCrop)


def testTheHintGoesByTheMethod(qtbot, panel) -> None:
    panel.setKind(SearchKind.similarTo)
    with qtbot.waitSignal(panel.changed):
        choose(panel, byHash)
    assert panel.hintLabel.text() == hints[SearchKind.similarTo] != cropHint
    choose(panel, byCrop)
    assert panel.hintLabel.text() == cropHint


def testTheMethodIsThereOnTheNextLaunch(qtbot, tmp_path) -> None:
    before = SearchParameters(kind=SearchKind.similarTo)
    before.similarity.likeMethod = byHash
    before.similarity.referenceImage = Path(tmp_path / "scan.jpg")
    section = LookForSection()
    qtbot.addWidget(section)
    section.loadFrom(before)

    again = SearchParameters()
    section.applyTo(again)
    assert again.similarity == before.similarity
    assert not section.indexBar.isVisibleTo(section)  # it needs no image index
