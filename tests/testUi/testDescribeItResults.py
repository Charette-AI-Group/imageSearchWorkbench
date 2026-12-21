"""Tests for a Describe It search on the Search Results tab, with a stand-in text model."""

from __future__ import annotations

import html

import numpy as np
import pytest
from searchFixtures import describe, makeImages, stampOf, withFolder

from imageSearchWorkbench.models.searchParameters import SearchKind
from imageSearchWorkbench.services.describeIt import describeItSearch
from imageSearchWorkbench.services.imageIndex import modelFiles
from imageSearchWorkbench.services.searchOutcomeText import describeHint
from imageSearchWorkbench.ui.searchResults.searchResultsView import SearchResultsView
from imageSearchWorkbench.ui.widgets.filmStrip import captionRole


class CanoeReader:
    """Stands in for the AI model's text half: every description points the first way."""

    def embed(self, text: str) -> np.ndarray:
        return np.array([1, 0, 0, 0], dtype=np.float32)


@pytest.fixture
def view(qtbot, monkeypatch):
    monkeypatch.setattr(modelFiles, "isTextInstalled", lambda model: True)
    monkeypatch.setattr(describeItSearch, "startTextModel", lambda model: CanoeReader())
    made = SearchResultsView()
    qtbot.addWidget(made)
    made.resize(900, 600)
    made.show()
    yield made
    made.shutDown(5000)  # the thumbnail loader runs until stopped


def testDescribeItListsTheBestMatchFirstWithNoCaptions(qtbot, view, tmp_path) -> None:
    house, canoe = makeImages(tmp_path, "house.png", "canoe.png")
    describe([stampOf(house), stampOf(canoe)],
             [np.array([0, 0, 1, 0], np.float32), np.array([1, 0, 0, 0], np.float32)])
    parameters = withFolder(tmp_path)
    parameters.kind = SearchKind.description
    parameters.textSearch.query = "a red canoe"

    view.showSearch(parameters)
    qtbot.waitUntil(lambda: not view.isSearching(), timeout=5000)

    strip = view.filmStrip
    assert strip.images() == [canoe, house]
    assert [strip.item(row).data(captionRole) for row in range(strip.count())] == [None, None]
    summary = view.summaryLabel.text()
    assert html.escape('All 2 images compared, the best match for "a red canoe" first.') in summary
    assert html.escape(describeHint) in summary
