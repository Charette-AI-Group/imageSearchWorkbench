"""What an image in the Search Results strip can be asked to do, besides being renamed.

Double-clicking opens it in the system's default viewer. Right-clicking offers
Open Image Location in File Explorer, which opens its folder with the image
selected, and Find Copies of This Image, which the window hands to the Search
Parameters tab to search for at once - unless the results are listed by group:
a Duplicates search shows each image's copies already.

Handing the image to Windows is services/fileOpenService.py; File Explorer is
asked on a thread of its own, as a slow folder can keep it waiting. What it did
goes on the status bar; why it could not, a failure, goes to a dialog. Both
reach the window through the results view, which forwards them as its own.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, Qt, Signal
from PySide6.QtWidgets import QMenu

from imageSearchWorkbench.services import fileOpenService
from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip

findCopiesText = "Find Copies of This Image"
showLocationText = "Open Image Location in File Explorer"


class ImageActions(QObject):
    findCopiesRequested = Signal(Path)
    statusMessage = Signal(str)
    errorMessage = Signal(str, str)  # title, the whole message

    def __init__(self, strip: FilmStrip, listedByGroup: Callable[[], bool],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.strip = strip
        self.listedByGroup = listedByGroup  # whether the strip shows Duplicates now
        self.tasks = TaskRunner(self)
        strip.imageActivated.connect(self.openImage)
        strip.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        strip.customContextMenuRequested.connect(self.onMenuRequested)

    def menuAt(self, point: QPoint) -> QMenu | None:
        """The right-click menu for the image at `point`, in the strip's viewport; None if none."""
        path = self.strip.imagePath(self.strip.indexAt(point).row())
        if path is None:
            return None
        menu = QMenu(self.strip)
        if not self.listedByGroup():
            menu.addAction(findCopiesText, lambda: self.findCopiesRequested.emit(path))
        menu.addAction(showLocationText, lambda: self.showLocation(path))
        return menu

    def onMenuRequested(self, point: QPoint) -> None:
        menu = self.menuAt(point)
        if menu is not None:
            menu.exec(self.strip.viewport().mapToGlobal(point))
            menu.deleteLater()

    def openImage(self, path: Path) -> None:
        """Hand the image to whatever the system opens that kind of file with."""
        try:
            self.statusMessage.emit(fileOpenService.openInViewer(path))
        except fileOpenService.OpenFailure as failure:
            self.errorMessage.emit("Open Image", str(failure))

    def showLocation(self, path: Path) -> None:
        """Open File Explorer at the image's folder, with the image selected."""
        self.tasks.run(lambda: fileOpenService.showInFileExplorer(path), self.statusMessage.emit,
                       lambda failure: self.errorMessage.emit("Open Image Location", str(failure)))

    def shutDown(self, waitMilliseconds: int) -> None:
        self.tasks.shutDown(waitMilliseconds)
