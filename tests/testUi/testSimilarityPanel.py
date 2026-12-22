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
from imageSearchWorkbench.ui.searchParameters.lookForSection import LookForSection
from imageSearchWorkbench.ui.searchParameters.similarityPanel import SimilarityPanel, cropHint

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


def methodSaved(panel: SimilarityPanel) -> SimilarityMethod:
    criteria = SimilarityCriteria()
    panel.applyTo(criteria)
    return criteria.method


def testOnlyLikeAnImageOffersCroppedOrPrintedCopy(panel) -> None:
    panel.setKind(SearchKind.similarTo)
    assert offered(panel) == [byHash, byAi, byCrop]
    assert panel.methodCombo.itemText(2) == "Cropped or Printed Copy"
    panel.setKind(SearchKind.duplicates)
    assert offered(panel) == [byHash, byAi]


def testDuplicatesFallsBackAndLikeAnImageKeepsItsMethod(qtbot, panel) -> None:
    panel.setKind(SearchKind.similarTo)
    choose(panel, byCrop)
    with qtbot.assertNotEmitted(panel.changed):  # going between cards is not a choice of method
        panel.setKind(SearchKind.duplicates)
    assert methodSaved(panel) == byHash

    panel.setKind(SearchKind.similarTo)
    assert methodSaved(panel) == byCrop


def testAMethodBothOfferCarriesOver(panel) -> None:
    panel.setKind(SearchKind.similarTo)
    choose(panel, byCrop)
    panel.setKind(SearchKind.duplicates)
    choose(panel, byAi)
    panel.setKind(SearchKind.similarTo)
    assert methodSaved(panel) == byAi  # the last one chosen


def testChoosingItSaysWhatItDoes(qtbot, panel) -> None:
    panel.setKind(SearchKind.similarTo)
    usual = panel.hintLabel.text()
    with qtbot.waitSignal(panel.changed):
        choose(panel, byCrop)
    assert panel.hintLabel.text() == cropHint != usual
    choose(panel, byHash)
    assert panel.hintLabel.text() == usual


def testTheMethodIsThereOnTheNextLaunch(qtbot, tmp_path) -> None:
    saved = SearchParameters(kind=SearchKind.similarTo)
    saved.similarity.method = byCrop
    saved.similarity.referenceImage = Path(tmp_path / "scan.jpg")
    section = LookForSection()
    qtbot.addWidget(section)
    section.loadFrom(saved)

    again = SearchParameters()
    section.applyTo(again)
    assert again.similarity == saved.similarity
    assert not section.indexBar.isVisibleTo(section)  # it needs no image index
