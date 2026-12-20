"""A title that opens and closes the controls under it.

Used for More Options, which keeps the options a first search does not need
out of the way, and for each filter of Narrow It Down, where the line beside
the title says what the filter is set to while it is closed - so the filters
in force can be seen at a glance without opening any of them.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QMouseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.ui.widgets.textTones import setTone

bodyIndent = 22  # px, so the controls sit under the title, clear of the arrow


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class FoldingSection(QWidget):
    toggled = Signal(bool)

    def __init__(self, title: str, body: QWidget, titleWidth: int = 0,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.body = body
        self.toggleButton = QToolButton()
        self.toggleButton.setText(title)
        # Not checkable: a checked tool button is painted filled, like a pressed key.
        self.opened = False
        self.toggleButton.setAutoRaise(True)
        self.toggleButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggleButton.setArrowType(Qt.ArrowType.RightArrow)
        if titleWidth:
            self.toggleButton.setMinimumWidth(titleWidth)
        self.toggleButton.clicked.connect(lambda: self.setOpen(not self.opened))

        self.summaryLabel = ClickableLabel()
        self.summaryLabel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.summaryLabel.setSizePolicy(QSizePolicy.Policy.Ignored,
                                        QSizePolicy.Policy.Preferred)  # elided, not widened
        self.summaryLabel.clicked.connect(self.toggleButton.click)
        self.summaryLabel.hide()

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(self.toggleButton)
        header.addWidget(self.summaryLabel, 1)
        if titleWidth == 0:
            header.addStretch()

        bodyLayout = QHBoxLayout()
        bodyLayout.setContentsMargins(bodyIndent, 0, 0, 0)
        bodyLayout.addWidget(body)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(header)
        layout.addLayout(bodyLayout)
        body.hide()

    def isOpen(self) -> bool:
        return self.opened

    def setOpen(self, open: bool) -> None:
        if open == self.opened:
            return
        self.opened = open
        self.toggleButton.setArrowType(Qt.ArrowType.DownArrow if open
                                       else Qt.ArrowType.RightArrow)
        self.body.setVisible(open)
        self.toggled.emit(open)

    def setSummary(self, text: str, isSet: bool) -> None:
        """What the controls inside say, shown beside the title; stronger once it is set."""
        self.summaryLabel.setText(text)
        self.summaryLabel.setToolTip(text)
        setTone(self.summaryLabel, "accent" if isSet else "muted")
        font = QFont(self.summaryLabel.font())
        font.setBold(isSet)
        self.summaryLabel.setFont(font)
        self.summaryLabel.show()
