"""What an image in the Search Results strip can be asked to do.

Double-clicking opens it in the system's default viewer; clicking its name, or
F2, renames it. Right-clicking offers the rest: Open Image Location in File
Explorer, which opens its folder with the image selected; Rotate Left and Rotate
Right, which turn the file itself, not just how it is shown; Delete, which moves
it to the Recycle Bin; and Find Copies of This Image, which the window hands to
the Search Parameters tab to search for at once - unless the results are listed
by group: a Duplicates search shows each image's copies already.

The work is done by services (fileOpenService, renameService and changeFile/),
on threads of their own, as a slow drive should not freeze the window. What was
done goes on the status bar; why it could not be, a failure, goes to a dialog.
Both reach the window through the results view, which forwards them as its own,
and which is told what became of the image, to keep the results true.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, Qt, Signal
from PySide6.QtWidgets import QMenu

from imageSearchWorkbench.services import fileOpenService
from imageSearchWorkbench.services.backgroundTask import TaskRunner
from imageSearchWorkbench.services.changeFile.recycleService import (
    describeRecycleError,
    recycleFile,
)
from imageSearchWorkbench.services.changeFile.rotateService import (
    canRotate,
    describeRotateError,
    rotateFile,
)
from imageSearchWorkbench.services.renameService import describeRenameError, renameFile
from imageSearchWorkbench.ui.widgets.filmStrip import FilmStrip

findCopiesText = "Find Copies of This Image"
showLocationText = "Open Image Location in File Explorer"
rotateLeftText = "Rotate Left"
rotateRightText = "Rotate Right"
deleteText = "Delete (Move to Recycle Bin)"
cannotRotateTip = "Only JPEG, TIFF, PNG and BMP images can be rotated without losing quality."


class ImageActions(QObject):
    findCopiesRequested = Signal(Path)
    renamed = Signal(Path, Path)  # what it was, and what it is now
    rotated = Signal(Path, int)  # the image, and its file's size now, in bytes
    deleted = Signal(Path)
    statusMessage = Signal(str)
    errorMessage = Signal(str, str)  # title, the whole message

    def __init__(self, strip: FilmStrip, listedByGroup: Callable[[], bool],
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.strip = strip
        self.listedByGroup = listedByGroup  # whether the strip shows Duplicates now
        self.tasks = TaskRunner(self)
        strip.imageActivated.connect(self.openImage)
        strip.renameRequested.connect(self.renameImage)
        strip.renameAbandoned.connect(self.onRenameAbandoned)
        strip.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        strip.customContextMenuRequested.connect(self.onMenuRequested)

    # -------------------------------------------------------------- menu --

    def menuAt(self, point: QPoint) -> QMenu | None:
        """The right-click menu for the image at `point`, in the strip's viewport; None if none."""
        path = self.strip.imagePath(self.strip.indexAt(point).row())
        if path is None:
            return None
        menu = QMenu(self.strip)
        menu.setToolTipsVisible(True)
        if not self.listedByGroup():
            menu.addAction(findCopiesText, lambda: self.findCopiesRequested.emit(path))
        menu.addAction(showLocationText, lambda: self.showLocation(path))
        menu.addSeparator()
        for text, right in ((rotateLeftText, False), (rotateRightText, True)):
            action = menu.addAction(text, lambda right=right: self.rotateImage(path, right))
            if not canRotate(path):
                action.setEnabled(False)
                action.setToolTip(cannotRotateTip)
        menu.addSeparator()
        menu.addAction(deleteText, lambda: self.deleteImage(path))
        return menu

    def onMenuRequested(self, point: QPoint) -> None:
        menu = self.menuAt(point)
        if menu is not None:
            menu.exec(self.strip.viewport().mapToGlobal(point))
            menu.deleteLater()

    # -------------------------------------------------------------- open --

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

    # ------------------------------------------------------------ change --

    def renameImage(self, row: int, newStem: str) -> None:
        """Rename the image at `row` to `newStem`, keeping its extension."""
        path = self.strip.imagePath(row)
        if path is None:
            return
        self.statusMessage.emit(f"Renaming {path.name}...")
        self.tasks.run(lambda: renameFile(path, newStem),
                       lambda new: self.renamed.emit(path, new),
                       lambda error: self.errorMessage.emit(
                           "Rename Image", describeRenameError(error, path, newStem)))

    def onRenameAbandoned(self, problem: str) -> None:
        self.statusMessage.emit(f"Not renamed: {problem}")

    def rotateImage(self, path: Path, right: bool) -> None:
        """Turn the image's file a quarter turn, to the right or left."""
        self.statusMessage.emit(f"Rotating {path.name}...")
        self.tasks.run(lambda: rotateFile(path, right),
                       lambda size: self.onRotated(path, right, size),
                       lambda error: self.errorMessage.emit(
                           "Rotate Image", describeRotateError(error, path)))

    def onRotated(self, path: Path, right: bool, size: int) -> None:
        self.rotated.emit(path, size)
        self.statusMessage.emit(f"Rotated {path.name} to the {'right' if right else 'left'}.")

    def deleteImage(self, path: Path) -> None:
        """Move the image to the Recycle Bin. Not asked about first: it can be restored."""
        self.statusMessage.emit(f"Moving {path.name} to the Recycle Bin...")
        self.tasks.run(lambda: recycleFile(path), lambda _done: self.deleted.emit(path),
                       lambda error: self.errorMessage.emit(
                           "Delete Image", describeRecycleError(error, path)))

    def shutDown(self, waitMilliseconds: int) -> None:
        self.tasks.shutDown(waitMilliseconds)
