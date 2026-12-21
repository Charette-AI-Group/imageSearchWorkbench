"""File Name Contains: the box at the top of What to Look For.

It works with every kind of search, so it comes first and is the largest
field on the tab. Under it, the three symbols it takes are always in view,
each drawn as a key with what it does beside it (and an example when pointed
at), then Details, which opens the manual where they are explained. A count
says how many images in the search folders the name keeps, counted in the
background once typing pauses (the tab asks NameCounter).
Enter starts the search; Recent lists the names searched for last.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.services import recentNamesService
from imageSearchWorkbench.ui.widgets.textTones import toneLabel

placeholderText = "Any name, or part of one: IMG_2041, Louise*Francois, Andy;Andie"


@dataclass(frozen=True)
class NameSymbol:
    key: str  # what is typed
    meaning: str  # beside it, in a few words
    example: str  # when pointed at


nameSymbols = (
    NameSymbol("*", "any characters",
               "* stands for any characters, or none:\nLouise*Francois finds "
               "Louise and Francois 1998.jpg"),
    NameSymbol("?", "one character",
               "? stands for exactly one character:\nGr?y finds Gray and Grey"),
    NameSymbol(";", "or: either name matches",
               "; separates names to look for; an image matching any one is kept:\n"
               "Andy;Andie finds Andy at the lake.jpg and andie 2004.jpg"),
)
detailsText = "Details"
detailsTip = "Open the user manual where File Name Contains and its symbols are explained."
manualSection = "file-name-contains"  # the manual's heading for this box
symbolKeyScale = 1.15  # the key a little larger than the words beside it
symbolStyle = """
QLabel#symbolKey {
    border: 1px solid palette(mid); border-radius: 3px; background: palette(button);
    color: palette(button-text); padding: 0px 5px;
}
QFrame#symbolDivider { background: palette(mid); border: none; }
"""
nameTip = (
    "Keep images whose file name contains this text, anywhere in the name.\n"
    "Upper and lower case are the same. Leave it empty for any name.\n\n"
    "*  stands for any characters, or none: Louise*Francois\n"
    "?  stands for exactly one character: Gr?y finds Gray and Grey\n"
    ";  separates alternatives: Andy;Andie finds either\n\n"
    "Press Enter to start the search."
)
noRecentText = "No Recent Names Yet"
countingText = "Counting..."
nameFontScale = 1.25


class FileNameBox(QWidget):
    submitted = Signal()  # Enter pressed in the box
    textChanged = Signal(str)
    manualRequested = Signal(str)  # Details clicked: the manual's section to open

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.titleLabel = QLabel("File Name Contains")
        font = QFont(self.titleLabel.font())
        font.setBold(True)
        self.titleLabel.setFont(font)

        self.nameEdit = QLineEdit()
        self.nameEdit.setObjectName("fileNameEdit")
        self.nameEdit.setPlaceholderText(placeholderText)
        self.nameEdit.setToolTip(nameTip)
        self.nameEdit.setClearButtonEnabled(True)
        large = QFont(self.nameEdit.font())
        large.setPointSizeF(large.pointSizeF() * nameFontScale)
        self.nameEdit.setFont(large)
        self.nameEdit.setMinimumHeight(self.nameEdit.sizeHint().height() + 8)
        self.nameEdit.addAction(QIcon.fromTheme(QIcon.ThemeIcon.EditFind),
                                QLineEdit.ActionPosition.LeadingPosition)
        self.nameEdit.textChanged.connect(self.textChanged)
        self.nameEdit.returnPressed.connect(self.submitted)
        self.titleLabel.setBuddy(self.nameEdit)

        self.recentMenu = QMenu(self)
        self.recentMenu.aboutToShow.connect(self.fillRecentMenu)
        self.recentButton = QToolButton()
        self.recentButton.setText("Recent")
        self.recentButton.setIcon(QIcon.fromTheme(QIcon.ThemeIcon.DocumentOpenRecent))
        self.recentButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.recentButton.setToolTip("Search again for a name searched for before.")
        self.recentButton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.recentButton.setMenu(self.recentMenu)
        self.recentButton.setMinimumHeight(self.nameEdit.minimumHeight())

        self.symbolsRow = self.buildSymbolsRow()
        # Grey, as it is not a link: blue, beside Details, it looked like one.
        self.countLabel = toneLabel("", "muted")
        self.countLabel.setAlignment(Qt.AlignmentFlag.AlignRight
                                     | Qt.AlignmentFlag.AlignVCenter)

        editRow = QHBoxLayout()
        editRow.addWidget(self.nameEdit, 1)
        editRow.addWidget(self.recentButton)
        hintRow = QHBoxLayout()
        hintRow.addWidget(self.symbolsRow)
        hintRow.addStretch()
        hintRow.addWidget(self.countLabel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self.titleLabel)
        layout.addLayout(editRow)
        layout.addLayout(hintRow)

    def buildSymbolsRow(self) -> QWidget:
        """The three symbols, apart from each other: a key, then what it does."""
        row = QWidget()
        row.setStyleSheet(symbolStyle)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        keyFont = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        keyFont.setBold(True)
        keyFont.setPointSizeF(self.font().pointSizeF() * symbolKeyScale)
        self.symbolKeys: list[QLabel] = []
        self.symbolMeanings: list[QLabel] = []
        for index, symbol in enumerate(nameSymbols):
            if index:
                layout.addSpacing(12)
                layout.addWidget(symbolDivider())
                layout.addSpacing(12)
            key = QLabel(symbol.key)
            key.setObjectName("symbolKey")
            key.setFont(keyFont)
            key.setAlignment(Qt.AlignmentFlag.AlignCenter)
            meaning = toneLabel(symbol.meaning, "muted")
            for label in (key, meaning):
                label.setToolTip(symbol.example)
            layout.addWidget(key)
            layout.addSpacing(6)
            layout.addWidget(meaning)
            self.symbolKeys.append(key)
            self.symbolMeanings.append(meaning)
        layout.addSpacing(18)
        self.detailsLink = QLabel(f'<a href="#{manualSection}" '
                                  f'style="text-decoration: none">{detailsText}</a>')
        self.detailsLink.setObjectName("fileNameDetailsLink")
        self.detailsLink.setToolTip(detailsTip)
        self.detailsLink.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        self.detailsLink.linkActivated.connect(
            lambda _link: self.manualRequested.emit(manualSection))
        layout.addWidget(self.detailsLink)
        return row

    def text(self) -> str:
        return self.nameEdit.text()

    def setText(self, text: str) -> None:
        self.nameEdit.setText(text)

    def showCount(self, text: str) -> None:
        self.countLabel.setText(text)

    def fillRecentMenu(self) -> None:
        self.recentMenu.clear()
        names = recentNamesService.loadRecentNames()
        for name in names:
            action = self.recentMenu.addAction(name)
            action.triggered.connect(lambda _checked=False, chosen=name: self.chooseRecent(chosen))
        if not names:
            self.recentMenu.addAction(noRecentText).setEnabled(False)

    def chooseRecent(self, name: str) -> None:
        self.nameEdit.setText(name)
        self.nameEdit.setFocus()


def symbolDivider() -> QFrame:
    """A short upright hairline between two symbols."""
    divider = QFrame()
    divider.setObjectName("symbolDivider")
    divider.setFixedWidth(1)
    divider.setFixedHeight(14)
    return divider
