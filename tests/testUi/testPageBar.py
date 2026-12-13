"""Tests for the page buttons under the film strip."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from imageSearchWorkbench.ui.widgets.pageBar import PageBar


@pytest.fixture
def bar(qtbot) -> PageBar:
    made = PageBar()
    qtbot.addWidget(made)
    made.show()
    return made


def offered(bar: PageBar) -> list[str]:
    """The numbers and gaps shown, in order, as their text."""
    shown = []
    for index in range(bar.numbers.count()):
        widget = bar.numbers.itemAt(index).widget()
        shown.append(widget.text())
    return shown


def testEveryPageOfAFewHasAButtonAndTheCurrentOneIsPressed(bar) -> None:
    bar.setPages(2, 3, "Images 501\u20131,000 of 1,200")

    assert offered(bar) == ["1", "2", "3"]
    assert bar.pageButton(2).isChecked() and bar.pageButton(2).font().bold()
    assert not bar.pageButton(1).isChecked()
    assert bar.rangeLabel.text() == "Images 501\u20131,000 of 1,200"


def testManyPagesLeaveGaps(bar) -> None:
    bar.setPages(10, 20, "")
    assert offered(bar) == ["1", "\u2026", "8", "9", "10", "11", "12", "\u2026", "20"]
    assert len(bar.findChildren(QLabel, "pageGap")) == 2


def testPreviousAndNextAreOffWhereThereIsNoneToGoTo(bar) -> None:
    bar.setPages(1, 3, "")
    assert not bar.previousButton.isEnabled() and bar.nextButton.isEnabled()
    bar.setPages(3, 3, "")
    assert bar.previousButton.isEnabled() and not bar.nextButton.isEnabled()


def testClickingAPageAsksForIt(qtbot, bar) -> None:
    bar.setPages(1, 5, "")
    with qtbot.waitSignal(bar.pageChosen) as chosen:
        qtbot.mouseClick(bar.pageButton(4), Qt.MouseButton.LeftButton)
    assert chosen.args == [4]


def testNextAndPreviousAskForTheNeighbours(qtbot, bar) -> None:
    bar.setPages(3, 5, "")
    with qtbot.waitSignal(bar.pageChosen) as chosen:
        qtbot.mouseClick(bar.nextButton, Qt.MouseButton.LeftButton)
    assert chosen.args == [4]
    with qtbot.waitSignal(bar.pageChosen) as chosen:
        qtbot.mouseClick(bar.previousButton, Qt.MouseButton.LeftButton)
    assert chosen.args == [2]


def testClickingTheCurrentPageAsksForNothingAndStaysPressed(qtbot, bar) -> None:
    bar.setPages(2, 5, "")
    asked: list = []
    bar.pageChosen.connect(asked.append)

    qtbot.mouseClick(bar.pageButton(2), Qt.MouseButton.LeftButton)

    assert asked == [] and bar.pageButton(2).isChecked()


def testTheKeyboardStaysInTheBarWhenItsButtonsAreRemade(qtbot, bar) -> None:
    bar.setPages(1, 5, "")
    bar.activateWindow()
    bar.pageButton(3).setFocus()
    qtbot.waitUntil(lambda: bar.pageButton(3).hasFocus(), timeout=2000)

    bar.setPages(3, 5, "")

    qtbot.waitUntil(lambda: bar.pageButton(3).hasFocus(), timeout=2000)


def testPageNumbersAreNarrowerThanOrdinaryButtons(bar) -> None:
    """The Windows style's 75 px minimum would spread a row of numbers across the panel."""
    bar.setPages(1, 13, "")
    assert bar.pageButton(1).width() < bar.nextButton.width()
    assert bar.pageButton(13).width() == bar.pageButton(1).width()  # two digits still fit
