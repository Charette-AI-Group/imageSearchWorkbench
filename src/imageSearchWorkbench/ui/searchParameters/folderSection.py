"""Search Folders: where to look, and which files count as images.

A folder found missing when the app opened stays in the list, marked, so a
drive that is only unplugged for now keeps its place; Remove Missing drops
them all at once.

Double-clicking a listed folder (or pressing Enter on it) opens the folder
dialog there, to pick a subfolder to narrow the search, a parent to widen it,
or another folder altogether; the choice takes the old folder's place.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services.folderCheckService import nearestExistingFolder
from imageSearchWorkbench.services.searchParametersService import parseExtensions
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection

changeTip = "Double-click to change this folder, or pick a subfolder or parent folder."
missingTip = ("This folder was not found when the app opened. "
              "Double-click to choose another folder in its place.")


class FolderSection(SearchSection):
    # The list of folders was changed by the user.
    foldersChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Search Folders", optional=False, parent=parent)
        self.missing: set[str] = set()

        self.folderList = QListWidget()
        self.folderList.setObjectName("folderList")
        self.folderList.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.folderList.setMinimumHeight(90)
        self.folderList.itemSelectionChanged.connect(self.updateButtons)
        self.folderList.itemActivated.connect(self.onFolderActivated)

        self.addFolderButton = QPushButton("Add Folder...")
        self.addFolderButton.clicked.connect(self.onAddFolder)
        self.removeFolderButton = QPushButton("Remove Selected")
        self.removeFolderButton.clicked.connect(self.removeSelected)
        self.removeMissingButton = QPushButton("Remove Missing")
        self.removeMissingButton.setToolTip("Remove the folders marked as not found.")
        self.removeMissingButton.clicked.connect(self.removeMissing)
        self.clearFoldersButton = QPushButton("Clear All")
        self.clearFoldersButton.clicked.connect(self.clearFolders)

        buttons = QVBoxLayout()
        for button in (self.addFolderButton, self.removeFolderButton,
                       self.removeMissingButton, self.clearFoldersButton):
            buttons.addWidget(button)
        buttons.addStretch()

        listRow = QHBoxLayout()
        listRow.addWidget(self.folderList, 1)
        listRow.addLayout(buttons)

        self.subfoldersCheck = QCheckBox("Include Subfolders")
        self.extensionsEdit = QLineEdit()
        self.extensionsEdit.setObjectName("extensionsEdit")
        self.extensionsEdit.setToolTip("File extensions to search, separated by commas.")

        form = QFormLayout()
        form.addRow(self.subfoldersCheck)
        form.addRow("File Types:", self.extensionsEdit)

        layout = QVBoxLayout(self)
        layout.addLayout(listRow)
        layout.addLayout(form)
        self.updateButtons()

    def folders(self) -> list[Path]:
        return [Path(self.folderList.item(i).text()) for i in range(self.folderList.count())]

    def addFolders(self, folders: list[Path]) -> None:
        """Add each folder once; adding one already listed does nothing."""
        known = {str(path) for path in self.folders()}
        added = False
        for folder in folders:
            text = str(folder)
            if text not in known:
                item = QListWidgetItem(text)
                item.setToolTip(changeTip)
                self.folderList.addItem(item)
                known.add(text)
                added = True
        self.updateButtons()
        if added:
            self.foldersChanged.emit()

    def markMissing(self, missing: list[Path]) -> None:
        """Flag the listed folders that were not found; the rest are shown as normal."""
        self.missing = {str(path) for path in missing}
        warning = self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxWarning)
        for row in range(self.folderList.count()):
            self.showMissing(self.folderList.item(row), warning)
        self.updateButtons()

    def showMissing(self, item: QListWidgetItem, warning: QIcon) -> None:
        isMissing = item.text() in self.missing
        font = QFont(item.font())
        font.setItalic(isMissing)
        item.setFont(font)
        item.setIcon(warning if isMissing else QIcon())
        item.setToolTip(missingTip if isMissing else changeTip)

    def missingFolders(self) -> list[Path]:
        """The listed folders that are marked as not found."""
        return [path for path in self.folders() if str(path) in self.missing]

    def removeMissing(self) -> None:
        self.removeRows(lambda item: item.text() in self.missing)

    def chooseFolder(self, title: str, start: Path | None) -> Path | None:
        """Ask for a folder, opening at `start`; None when the dialog is cancelled."""
        chosen = QFileDialog.getExistingDirectory(self, title, str(start or ""))
        return Path(chosen) if chosen else None

    def onAddFolder(self) -> None:
        start = self.folders()[-1] if self.folders() else None
        chosen = self.chooseFolder("Add Search Folder", start)
        if chosen is not None:
            self.addFolders([chosen])

    def onFolderActivated(self, item: QListWidgetItem) -> None:
        """Open the dialog at this folder, so a child or parent is one step away."""
        current = Path(item.text())
        chosen = self.chooseFolder("Change Search Folder", nearestExistingFolder(current))
        if chosen is not None and chosen != current:
            self.replaceFolder(self.folderList.row(item), chosen)

    def replaceFolder(self, row: int, folder: Path) -> None:
        """Put `folder` in place of the one at `row`, keeping its position.

        If `folder` is already listed elsewhere the row simply goes, so a folder
        is never listed twice.
        """
        item = self.folderList.item(row)
        self.missing.discard(item.text())
        if str(folder) in {str(path) for path in self.folders()}:
            self.folderList.takeItem(row)
        else:
            item.setText(str(folder))
            warning = self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxWarning)
            self.showMissing(item, warning)  # the folder just chosen exists
        self.updateButtons()
        self.foldersChanged.emit()

    def removeSelected(self) -> None:
        self.removeRows(lambda item: item.isSelected())

    def removeRows(self, matches) -> None:
        doomed = [item for item in self.folderList.findItems("*", Qt.MatchFlag.MatchWildcard)
                  if matches(item)]
        for item in doomed:
            self.missing.discard(item.text())
            self.folderList.takeItem(self.folderList.row(item))
        self.updateButtons()
        if doomed:
            self.foldersChanged.emit()

    def clearFolders(self) -> None:
        hadFolders = self.folderList.count() > 0
        self.folderList.clear()
        self.missing.clear()
        self.updateButtons()
        if hadFolders:
            self.foldersChanged.emit()

    def updateButtons(self) -> None:
        self.removeFolderButton.setEnabled(bool(self.folderList.selectedItems()))
        self.removeMissingButton.setEnabled(bool(self.missingFolders()))
        self.clearFoldersButton.setEnabled(self.folderList.count() > 0)

    def loadFrom(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        self.folderList.clear()
        self.missing.clear()
        self.blockSignals(True)  # showing saved folders is not the user changing them
        self.addFolders(folder.folders)
        self.blockSignals(False)
        self.subfoldersCheck.setCheckState(
            Qt.CheckState.Checked if folder.includeSubfolders else Qt.CheckState.Unchecked
        )
        self.extensionsEdit.setText(", ".join(folder.extensions))

    def applyTo(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        folder.folders = self.folders()
        folder.includeSubfolders = self.subfoldersCheck.isChecked()
        folder.extensions = parseExtensions(self.extensionsEdit.text())
