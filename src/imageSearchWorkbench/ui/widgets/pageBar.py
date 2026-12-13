"""The row of page buttons under the film strip, as under a web search's results.

  Images 501-1,000 of 2,345   < Previous   1  [2]  3  4  5   Next >

The current page is the pressed button. Which numbers are offered, and where
the ellipses go, is resultPagesService.pageNumbers. The bar only says which
page was chosen (`pageChosen`); the results view decides what that shows.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from imageSearchWorkbench.services.resultPagesService import pageNumbers

previousText = "‹ Previous"
nextText = "Next ›"
# px. The Windows style makes every push button at least 75 px wide, too wide for
# a row of page numbers; these are this wide, or as wide as their digits need.
pageButtonWidth = 40
pageButtonPadding = 20  # px beside the digits


class PageBar(QWidget):
    pageChosen = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current = 1
        self.count = 0
        self.pageButtons: dict[int, QPushButton] = {}
        self.rangeLabel = QLabel()
        self.rangeLabel.setObjectName("pageRangeLabel")
        self.rangeLabel.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.previousButton = QPushButton(previousText)
        self.previousButton.setObjectName("previousPageButton")
        self.previousButton.setToolTip("The previous page of images")
        self.previousButton.clicked.connect(lambda: self.choose(self.current - 1))
        self.nextButton = QPushButton(nextText)
        self.nextButton.setObjectName("nextPageButton")
        self.nextButton.setToolTip("The next page of images")
        self.nextButton.clicked.connect(lambda: self.choose(self.current + 1))
        self.numbers = QHBoxLayout()
        self.numbers.setSpacing(4)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.addStretch(1)
        layout.addWidget(self.rangeLabel)
        layout.addSpacing(16)
        layout.addWidget(self.previousButton)
        layout.addLayout(self.numbers)
        layout.addWidget(self.nextButton)
        layout.addStretch(1)

    def setPages(self, current: int, count: int, rangeText: str, widestText: str = "") -> None:
        """Show page `current` of `count` as chosen; `rangeText` says what it holds.

        `widestText` is the longest `rangeText` any page of these could have. The
        label keeps that width, so the buttons do not shift from page to page.
        """
        hadFocus = any(button.hasFocus() for button in self.pageButtons.values())
        self.current, self.count = current, count
        self.rangeLabel.setText(rangeText)
        widest = max(rangeText, widestText, key=self.rangeLabel.fontMetrics().horizontalAdvance)
        self.rangeLabel.setMinimumWidth(self.rangeLabel.fontMetrics().horizontalAdvance(widest))
        self.previousButton.setEnabled(current > 1)
        self.nextButton.setEnabled(current < count)
        self.clearNumbers()
        for page in pageNumbers(current, count):
            self.numbers.addWidget(self.makeButton(page) if page else self.makeGap())
        if hadFocus:  # the button that had it is gone; keep the keyboard in the bar
            self.pageButtons[current].setFocus()

    def clearNumbers(self) -> None:
        while (item := self.numbers.takeAt(0)) is not None:
            if widget := item.widget():
                widget.hide()
                widget.deleteLater()
        self.pageButtons.clear()

    def makeButton(self, page: int) -> QPushButton:
        button = QPushButton(f"{page:,}")
        button.setObjectName(f"pageButton{page}")
        button.setCheckable(True)
        button.setChecked(page == self.current)
        if page == self.current:
            font = button.font()
            font.setBold(True)
            button.setFont(font)
            button.setToolTip(f"Page {page:,}, shown now")
        else:
            button.setToolTip(f"Page {page:,} of {self.count:,}")
        digits = button.fontMetrics().horizontalAdvance(button.text())
        button.setFixedWidth(max(pageButtonWidth, digits + pageButtonPadding))
        # Clicking the current page leaves it pressed; any other shows that page.
        button.clicked.connect(lambda _checked=False, page=page: self.choose(page))
        self.pageButtons[page] = button
        return button

    @staticmethod
    def makeGap() -> QLabel:
        gap = QLabel("…")
        gap.setObjectName("pageGap")
        gap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gap.setMinimumWidth(pageButtonWidth // 2)
        return gap

    def choose(self, page: int) -> None:
        if page == self.current:
            self.pageButtons[page].setChecked(True)
            return
        if 1 <= page <= self.count:
            self.pageChosen.emit(page)

    def pageButton(self, page: int) -> QPushButton | None:
        """The button for `page`, if one is offered (tests and keyboard focus use it)."""
        return self.pageButtons.get(page)

