"""The base for one step of the Search Parameters tab.

The tab reads top to bottom as numbered steps: where to look, what to look
for, and what to narrow it down by. Each step is a card with its number and
title; its controls go in `bodyLayout`.

A section shows part of a SearchParameters and writes it back. The tab only
knows the list of sections, so it loads, reads and resets every one the same
way. `changed` says the user changed something, so the sentence beside Start
Search can follow.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.ui.widgets.textTones import toneLabel

numberSize = 24  # px, the round badge holding the step's number

stepStyle = f"""
QFrame#stepCard {{
    border: 1px solid palette(mid); border-radius: 8px; background: palette(base);
}}
QFrame#stepDivider {{ background: palette(mid); border: none; }}
QLabel#stepNumber {{
    background: palette(highlight); color: palette(highlighted-text);
    border-radius: {numberSize // 2}px; font-weight: bold;
}}
"""


class SearchSection(QFrame):
    changed = Signal()

    def __init__(self, number: int, title: str, hint: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("stepCard")
        self.setStyleSheet(stepStyle)

        self.numberLabel = QLabel(str(number))
        self.numberLabel.setObjectName("stepNumber")
        self.numberLabel.setFixedSize(numberSize, numberSize)
        self.numberLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.titleLabel = QLabel(title)
        font = QFont(self.titleLabel.font())
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.15)
        self.titleLabel.setFont(font)
        self.hintLabel = toneLabel(hint, "muted")

        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(self.numberLabel)
        header.addWidget(self.titleLabel)
        header.addWidget(self.hintLabel)
        header.addStretch()

        self.bodyLayout = QVBoxLayout()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(10)
        layout.addLayout(header)
        layout.addLayout(self.bodyLayout)

    def title(self) -> str:
        return self.titleLabel.text()

    def loadFrom(self, parameters: SearchParameters) -> None:
        """Show what `parameters` holds for this section."""
        raise NotImplementedError

    def applyTo(self, parameters: SearchParameters) -> None:
        """Write this section's controls into `parameters`."""
        raise NotImplementedError
