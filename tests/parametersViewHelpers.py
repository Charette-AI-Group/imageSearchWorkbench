"""Making Search Parameters tabs in tests, and ending their threads afterwards."""

from __future__ import annotations

import pytest

from imageSearchWorkbench.ui.searchParameters.searchParametersView import SearchParametersView

madeViews: list[SearchParametersView] = []


@pytest.fixture(autouse=True)
def shutDownViews():
    """Each view counts its folders and names on threads; end those as the window does."""
    yield
    while madeViews:
        madeViews.pop().shutDown(5000)


def makeView(qtbot) -> SearchParametersView:
    view = SearchParametersView()
    qtbot.addWidget(view)
    madeViews.append(view)
    return view
