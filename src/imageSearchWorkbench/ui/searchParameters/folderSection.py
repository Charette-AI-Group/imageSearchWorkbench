"""Step 1, Where to Look: the search folders, and which files count as images.

A folder found missing when the app opened stays in the list, marked, so a
drive that is only unplugged for now keeps its place; Remove Missing drops
them all at once.

Double-clicking a listed folder (or pressing Enter on it) opens the folder
dialog there, to pick a subfolder to narrow the search, a parent to widen it,
or another folder altogether; the choice takes the old folder's place.

The list is always in path order (`folderSortKey`), however and whenever the
folders were added.

Add Folders... opens where it was last used (browseFolderService).

Either dialog picks several folders at once: Ctrl-click each one, or
Shift-click the first and last of a run.

Next to each folder, Images Found says how many files of each type it holds,
counted off the interface thread (FolderCounter). Counts follow File Types and
Include Subfolders, so changing either counts again. File Types sits under
More Options: the usual image types are listed already.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QStyle,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from imageSearchWorkbench.models.folderImageCount import CountCriteria, FolderImageCount
from imageSearchWorkbench.models.searchParameters import SearchParameters
from imageSearchWorkbench.services import browseFolderService
from imageSearchWorkbench.services.folderCheckService import nearestExistingFolder
from imageSearchWorkbench.services.folderCountService import (
    FolderCounter,
    describeCount,
    explainCount,
)
from imageSearchWorkbench.services.searchParametersService import (
    folderSortKey,
    parseExtensions,
)
from imageSearchWorkbench.ui.dialogs.folderPicker import chooseFolders
from imageSearchWorkbench.ui.searchParameters.folderTable import (
    FolderTable,
    countColumn,
    folderColumn,
)
from imageSearchWorkbench.ui.searchParameters.searchSection import SearchSection
from imageSearchWorkbench.ui.widgets.foldingSection import FoldingSection

changeTip = ("Double-click to change this folder, or pick subfolders or a parent folder. "
             "Ctrl-click picks several folders, Shift-click a run of them.")
addTip = "Ctrl-click to pick several folders, or Shift-click the first and last of a run."
missingTip = ("This folder was not found when the app opened. "
              "Double-click to choose another folder in its place.")
countingText = "Counting..."
countingTip = "Counting the image files in this folder."
fileTypesPause = 600  # ms of no typing in File Types before counting again


class FolderSection(SearchSection):
    # The list of folders was changed by the user.
    foldersChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(1, "Where to Look", parent=parent)
        self.missing: set[str] = set()
        self.loading = False

        self.folderList = FolderTable()
        self.folderList.setObjectName("folderList")
        self.folderList.setMinimumHeight(110)
        self.folderList.itemSelectionChanged.connect(self.updateButtons)
        self.folderList.itemActivated.connect(self.onFolderActivated)

        self.addFolderButton = QPushButton("Add Folders...")
        self.addFolderButton.setToolTip(addTip)
        self.addFolderButton.clicked.connect(self.onAddFolder)
        self.removeFolderButton = QPushButton("Remove Selected")
        self.removeFolderButton.clicked.connect(self.removeSelected)
        self.removeMissingButton = QPushButton("Remove Missing")
        self.removeMissingButton.setToolTip("Remove the folders marked as not found.")
        self.removeMissingButton.clicked.connect(self.removeMissing)
        self.clearFoldersButton = QPushButton("Clear All")
        self.clearFoldersButton.clicked.connect(self.clearFolders)
        self.folderList.keepSelectionFor(self.removeFolderButton)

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
        options = QWidget()
        optionsForm = QFormLayout(options)
        optionsForm.setContentsMargins(0, 0, 0, 0)
        optionsForm.addRow("File Types:", self.extensionsEdit)
        self.moreOptions = FoldingSection("More Options", options)

        self.bodyLayout.addLayout(listRow)
        self.bodyLayout.addWidget(self.subfoldersCheck)
        self.bodyLayout.addWidget(self.moreOptions)

        self.counter = FolderCounter(self)
        self.counter.counted.connect(self.showCount)
        self.fileTypesTimer = QTimer(self)
        self.fileTypesTimer.setSingleShot(True)
        self.fileTypesTimer.setInterval(fileTypesPause)
        self.fileTypesTimer.timeout.connect(self.refreshCounts)
        self.extensionsEdit.textChanged.connect(self.fileTypesTimer.start)
        self.subfoldersCheck.toggled.connect(self.refreshCounts)
        for signal in (self.foldersChanged, self.subfoldersCheck.toggled,
                       self.extensionsEdit.textChanged):
            signal.connect(self.changed)
        self.updateButtons()

    def folders(self) -> list[Path]:
        return [Path(item.text(folderColumn)) for item in self.folderList.items()]

    def addFolders(self, folders: list[Path]) -> None:
        """Add each folder once; adding one already listed does nothing."""
        fresh = self.unlisted(folders)
        for text in fresh:
            self.folderList.addRow(text, changeTip)
        self.sortList()
        self.showFirstOf(fresh)
        self.updateButtons()
        self.refreshCounts()
        if fresh:
            self.foldersChanged.emit()

    def sortList(self) -> None:
        """Put the listed folders in path order, keeping what is selected."""
        self.folderList.sortRows(lambda item: folderSortKey(Path(item.text(folderColumn))))

    def showFirstOf(self, texts: list[str]) -> None:
        """Scroll to the first of these folders in the list, which may be anywhere in it."""
        rows = [self.folderList.row(item) for item in map(self.folderList.itemFor, texts)
                if item is not None]
        if rows:
            self.folderList.scrollToItem(self.folderList.item(min(rows)))

    def unlisted(self, folders: list[Path]) -> list[str]:
        """The folders not listed yet, each once, in the order given."""
        known = {str(path) for path in self.folders()}
        return [text for text in dict.fromkeys(str(folder) for folder in folders)
                if text not in known]

    def markMissing(self, missing: list[Path]) -> None:
        """Flag the listed folders that were not found; the rest are shown as normal."""
        self.missing = {str(path) for path in missing}
        warning = self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxWarning)
        for row in range(self.folderList.count()):
            self.showMissing(self.folderList.item(row), warning)
        self.updateButtons()

    def showMissing(self, item: QTreeWidgetItem, warning: QIcon) -> None:
        isMissing = item.text(folderColumn) in self.missing
        font = QFont(item.font(folderColumn))
        font.setItalic(isMissing)
        item.setFont(folderColumn, font)
        item.setIcon(folderColumn, warning if isMissing else QIcon())
        item.setToolTip(folderColumn, missingTip if isMissing else changeTip)

    def missingFolders(self) -> list[Path]:
        """The listed folders that are marked as not found."""
        return [path for path in self.folders() if str(path) in self.missing]

    def removeMissing(self) -> None:
        self.removeRows(lambda item: item.text(folderColumn) in self.missing)

    def chooseFolders(self, title: str, start: Path | None) -> list[Path]:
        """Ask for one or more folders, opening at `start`; empty when cancelled."""
        return chooseFolders(self, title, start)

    def onAddFolder(self) -> None:
        key, listed = browseFolderService.searchFoldersKey, self.folders()
        start = browseFolderService.startFor(key, listed[-1].parent if listed else None)
        chosen = self.chooseFolders("Add Search Folders", start)
        if chosen:  # they were picked in the folder that holds them
            browseFolderService.remember(key, chosen[0].parent)
        self.addFolders(chosen)

    def onFolderActivated(self, item: QTreeWidgetItem, _column: int = folderColumn) -> None:
        """Open the dialog at this folder, so a child or parent is one step away."""
        current = Path(item.text(folderColumn))
        chosen = self.chooseFolders("Change Search Folder", nearestExistingFolder(current))
        if chosen and chosen != [current]:
            self.replaceFolder(self.folderList.row(item), chosen)

    def replaceFolder(self, row: int, folders: list[Path]) -> None:
        """Put `folders` in place of the one at `row`; the list stays in path order.

        A folder already listed elsewhere is not added again, so a folder is
        never listed twice; if all of them are, the row simply goes. The new
        rows are not marked missing: they were just chosen, so they exist.
        """
        old = self.folderList.takeRow(row)
        self.missing.discard(old.text(folderColumn))
        fresh = self.unlisted(folders)
        for text in fresh:
            self.folderList.addRow(text, changeTip)
        self.sortList()
        self.showFirstOf(fresh)
        self.updateButtons()
        self.refreshCounts()
        self.foldersChanged.emit()

    def removeSelected(self) -> None:
        self.removeRows(lambda item: item.isSelected())

    def removeRows(self, matches) -> None:
        doomed = [item for item in self.folderList.items() if matches(item)]
        for item in doomed:
            self.missing.discard(item.text(folderColumn))
            self.folderList.takeRow(self.folderList.row(item))
        if doomed:
            self.folderList.unselectAll()  # no frame left on whichever row moved up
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

    # ---------------------------------------------------------- counting --

    def countCriteria(self) -> CountCriteria:
        return CountCriteria(self.subfoldersCheck.isChecked(),
                             parseExtensions(self.extensionsEdit.text()))

    def refreshCounts(self) -> None:
        """Count what has not been counted for the current criteria, and show what has."""
        if self.loading:
            return  # one count once everything is in place, not one per field
        self.fileTypesTimer.stop()
        self.counter.want(self.folders(), self.countCriteria())
        for item in self.folderList.items():
            count = self.counter.resultFor(Path(item.text(folderColumn)))
            if count is None:
                self.folderList.setCount(item, countingText, countingTip)
            else:
                self.folderList.setCount(item, describeCount(count), explainCount(count))

    def showCount(self, count: FolderImageCount) -> None:
        item = self.folderList.itemFor(str(count.folder))
        if item is not None:
            self.folderList.setCount(item, describeCount(count), explainCount(count))

    def countFor(self, folder: Path) -> str:
        """What Images Found shows for `folder` now."""
        item = self.folderList.itemFor(str(folder))
        return item.text(countColumn) if item is not None else ""

    def shutDown(self, waitMilliseconds: int) -> None:
        self.fileTypesTimer.stop()
        self.counter.shutDown(waitMilliseconds)

    # ------------------------------------------------------- parameters --

    def loadFrom(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        self.folderList.clear()
        self.missing.clear()
        self.loading = True
        self.blockSignals(True)  # showing saved folders is not the user changing them
        self.addFolders(folder.folders)
        self.blockSignals(False)
        self.subfoldersCheck.setCheckState(
            Qt.CheckState.Checked if folder.includeSubfolders else Qt.CheckState.Unchecked
        )
        self.extensionsEdit.setText(", ".join(folder.extensions))
        self.loading = False
        self.refreshCounts()

    def applyTo(self, parameters: SearchParameters) -> None:
        folder = parameters.folder
        folder.folders = self.folders()
        folder.includeSubfolders = self.subfoldersCheck.isChecked()
        folder.extensions = parseExtensions(self.extensionsEdit.text())
