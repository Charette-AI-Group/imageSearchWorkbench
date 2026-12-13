"""Search Folders: where to look, and which files count as images."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from imagesSearchTool.models.searchParameters import SearchParameters
from imagesSearchTool.services.searchParametersService import parseExtensions
from imagesSearchTool.ui.searchParameters.searchSection import SearchSection


class FolderSection(SearchSection):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Search Folders", optional=False, parent=parent)

        self.folderList = QListWidget()
        self.folderList.setObjectName("folderList")
        self.folderList.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.folderList.setMinimumHeight(90)
        self.folderList.itemSelectionChanged.connect(self.updateButtons)

        self.addFolderButton = QPushButton("Add Folder...")
        self.addFolderButton.clicked.connect(self.onAddFolder)
        self.removeFolderButton = QPushButton("Remove Selected")
        self.removeFolderButton.clicked.connect(self.removeSelected)
        self.clearFoldersButton = QPushButton("Clear All")
        self.clearFoldersButton.clicked.connect(self.clearFolders)

        buttons = QVBoxLayout()
        for button in (self.addFolderButton, self.removeFolderButton, self.clearFoldersButton):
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
        for folder in folders:
            text = str(folder)
            if text not in known:
                self.folderList.addItem(text)
                known.add(text)
        self.updateButtons()

    def onAddFolder(self) -> None:
        start = str(self.folders()[-1]) if self.folders() else ""
        chosen = QFileDialog.getExistingDirectory(self, "Add Search Folder", start)
        if chosen:
            self.addFolders([Path(chosen)])

    def removeSelected(self) -> None:
        for item in self.folderList.selectedItems():
            self.folderList.takeItem(self.folderList.row(item))
        self.updateButtons()

    def clearFolders(self) -> None:
        self.folderList.clear()
        self.updateButtons()

    def updateButtons(self) -> None:
        self.removeFolderButton.setEnabled(bool(self.folderList.selectedItems()))
        self.clearFoldersButton.setEnabled(self.folderList.count() > 0)

    def loadFrom(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        self.folderList.clear()
        self.addFolders(folder.folders)
        self.subfoldersCheck.setCheckState(
            Qt.CheckState.Checked if folder.includeSubfolders else Qt.CheckState.Unchecked
        )
        self.extensionsEdit.setText(", ".join(folder.extensions))

    def applyTo(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        folder.folders = self.folders()
        folder.includeSubfolders = self.subfoldersCheck.isChecked()
        folder.extensions = parseExtensions(self.extensionsEdit.text())
