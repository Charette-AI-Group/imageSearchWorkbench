"""The box a film-strip name turns into while it is renamed.

Only the name part can be typed in; the extension sits beside it as plain
text, so it cannot be changed by accident. A line above says, as you type,
whether the name can be used: a name another file in the folder already has
is shown in red with what to do, and Enter does not rename until it is fixed.

The folder's names arrive from a background read (`setNames`); until then
only the name itself is checked, and the line says so.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QFocusEvent, QPalette
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from imageSearchWorkbench.services.renameService import checkName, splitName

hintText = "Enter to rename, Esc to cancel."
checkingText = "Checking the folder for that name..."
unreadText = "The folder could not be read; the name is checked when you press Enter."


def problemColour(palette: QPalette) -> QColor:
    """A red that reads on the theme's background, dark or light."""
    dark = palette.color(QPalette.ColorRole.Window).lightness() < 128
    return QColor("#ff8a80") if dark else QColor("#c42b1c")


class FileNameEditor(QFrame):
    # Focus went somewhere outside the editor: the edit is over, one way or the other.
    focusLeft = Signal()

    def __init__(self, path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.path = path
        self.originalStem, self.suffix = splitName(path)
        self.names: frozenset[str] | None = None
        self.namesUnread = False
        self.ended = False  # committed or cancelled; a later focus change means nothing
        self.setObjectName("fileNameEditor")
        self.setAutoFillBackground(True)
        self.setFrameShape(QFrame.Shape.StyledPanel)

        self.messageLabel = QLabel()
        self.messageLabel.setObjectName("renameMessage")
        self.nameEdit = QLineEdit(self.originalStem)
        self.nameEdit.setObjectName("nameEdit")
        self.nameEdit.selectAll()
        self.nameEdit.textChanged.connect(self.recheck)
        self.nameEdit.installEventFilter(self)
        self.extensionLabel = QLabel(self.suffix)
        self.extensionLabel.setObjectName("extensionLabel")
        self.extensionLabel.setToolTip("The extension stays as it is.")

        row = QHBoxLayout()
        row.setSpacing(2)
        row.addWidget(self.nameEdit, 1)
        row.addWidget(self.extensionLabel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)
        layout.addWidget(self.messageLabel)
        layout.addLayout(row)
        self.setFocusProxy(self.nameEdit)
        self.recheck()

    def setNames(self, names: frozenset[str]) -> None:
        """The folder's names, casefolded, read in the background."""
        self.names = names
        self.recheck()

    def setNamesUnread(self, _error: Exception) -> None:
        self.namesUnread = True
        self.recheck()

    def newStem(self) -> str:
        return self.nameEdit.text()

    def newName(self) -> str:
        return self.newStem() + self.suffix

    def isChanged(self) -> bool:
        return self.newStem() != self.originalStem

    def problem(self) -> str:
        """What is wrong with the name typed; empty when it can be used."""
        return checkName(self.newStem(), self.suffix, self.path.name, self.names)

    def recheck(self) -> None:
        problem = self.problem()
        palette = self.nameEdit.palette()
        normal = self.palette().color(QPalette.ColorRole.Text)
        palette.setColor(QPalette.ColorRole.Text, problemColour(palette) if problem else normal)
        self.nameEdit.setPalette(palette)
        if problem:
            text, colour = problem, problemColour(self.palette())
        else:
            text = (unreadText if self.namesUnread
                    else checkingText if self.names is None else hintText)
            colour = self.palette().color(QPalette.ColorRole.PlaceholderText)
        self.messageLabel.setText(text)
        self.messageLabel.setStyleSheet(f"color: {colour.name()};")

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (watched is self.nameEdit and event.type() == QEvent.Type.FocusOut
                and isinstance(event, QFocusEvent)
                and event.reason() != Qt.FocusReason.PopupFocusReason  # its own menu
                and not self.ended):
            self.focusLeft.emit()
        return False
