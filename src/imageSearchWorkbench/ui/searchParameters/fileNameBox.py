"""File Name Contains: the box at the top of What to Look For.

It works with every kind of search, so it comes first and is the largest
field on the tab. Under it, the three symbols it takes are always in view,
and a count says how many images in the search folders the name keeps,
counted in the background once typing pauses (the tab asks NameCounter).
Enter starts the search; Recent lists the names searched for last.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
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
symbolsText = "*  any characters      ?  one character      ;  or"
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

        self.symbolsLabel = toneLabel(symbolsText, "muted")
        self.countLabel = toneLabel("", "accent")
        self.countLabel.setAlignment(Qt.AlignmentFlag.AlignRight
                                     | Qt.AlignmentFlag.AlignVCenter)

        editRow = QHBoxLayout()
        editRow.addWidget(self.nameEdit, 1)
        editRow.addWidget(self.recentButton)
        hintRow = QHBoxLayout()
        hintRow.addWidget(self.symbolsLabel)
        hintRow.addStretch()
        hintRow.addWidget(self.countLabel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self.titleLabel)
        layout.addLayout(editRow)
        layout.addLayout(hintRow)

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
